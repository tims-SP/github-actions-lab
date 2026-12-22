// Lab-only R75: demand-triggered font verification; unchanged upstream application and helpers.
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile, mkdir, writeFile } from 'node:fs/promises';
import { resolve, extname, sep } from 'node:path';
import { pathToFileURL } from 'node:url';
import { performance as hostClock } from 'node:perf_hooks';

const [mode, rootArg, upstreamArg, outputArg] = process.argv.slice(2);
const dpr = Number(process.env.LAB_DPR || '1');
assert.ok([1, 3].includes(dpr), 'DPR must be 1 or 3');
const root = resolve(rootArg), upstream = resolve(upstreamArg), output = resolve(outputArg);
await mkdir(output, { recursive: true });
const fromUpstream = name => import(pathToFileURL(resolve(upstream, 'scripts', name)).href);
const { chromiumArgs, assertRenderedPng } = await fromUpstream('web-smoke.mjs');
const { inputSmoke, RUNE_CANVAS_SELECTOR: selector } = await fromUpstream('web-input-smoke.mjs');
const { clockSmoke, cpuClickClockSmoke } = await fromUpstream('web-clock-smoke.mjs');
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const requests = [], observations = [], errors = [];
const server = createServer(async (req, res) => {
    const pathname = new URL(req.url, 'http://localhost').pathname;
    const path = resolve(root, '.' + pathname.replace(/\/$/, '/index.html'));
    let status = 200;
    try {
        if (!path.startsWith(root + sep)) { status = 403; res.writeHead(status).end(); return; }
        const bytes = await readFile(path);
        res.setHeader('Content-Type', ({ '.wasm': 'application/wasm', '.js': 'text/javascript', '.html': 'text/html', '.ttf': 'font/ttf' })[extname(path)] || 'application/octet-stream');
        res.end(bytes);
    } catch { status = 404; res.writeHead(status).end(); }
    finally { requests.push({ url: req.url, status, ms: hostClock.now() }); }
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const url = 'http://127.0.0.1:' + server.address().port;
let browser, page, failure = null;
const sample = async label => {
    const data = await page.evaluate(() => ({
        proof: window.__proof, pointer: window.__pointerTrace,
        focus: document.activeElement?.tagName,
        resources: performance.getEntriesByType('resource').map(e => ({
            name: e.name, startTime: e.startTime, responseEnd: e.responseEnd,
            responseStatus: e.responseStatus, transferSize: e.transferSize
        }))
    }));
    observations.push({ label, ...data });
    return data;
};
try {
    browser = await chromium.launch({ headless: true, executablePath: process.env.CHROMIUM_PATH, args: chromiumArgs() });
    // Execute upstream clock tests in isolation, even if input/momentum/fonts fail.
    if (mode === 'clock') {
        // Change only resolution of the upstream helper's context, not its assertions or clock.
        const controlledBrowser = { newContext: opts => browser.newContext({ ...opts, deviceScaleFactor: dpr }) };
        await clockSmoke(controlledBrowser, url);
    }
    else if (mode === 'cpu-clock') await cpuClickClockSmoke(browser, url);
    else {
        const context = await browser.newContext({ viewport: { width: 390, height: 760 }, deviceScaleFactor: dpr,
            hasTouch: true, isMobile: true, permissions: ['clipboard-read', 'clipboard-write'], colorScheme: 'dark' });
        page = await context.newPage();
        page.on('pageerror', e => errors.push({ kind: 'pageerror', message: e.message }));
        page.on('console', m => { if (m.type() === 'error') errors.push({ kind: 'console', message: m.text() }); });
        page.on('requestfailed', r => errors.push({ kind: 'requestfailed', url: r.url(), failure: r.failure() }));
        await page.addInitScript(() => {
            window.RUNE_CPU_FIRST = 'off';
            delete ResizeObserverEntry.prototype.devicePixelContentBoxSize;
            window.__proof = { submits: 0, rafs: 0, gpuErrors: [] };
            window.__pointerTrace = [];
            for (const type of ['pointerdown','pointermove','pointerup','pointercancel','touchstart','touchmove','touchend','touchcancel']) {
                window.addEventListener(type, e => {
                    if (window.__pointerTrace.length < 256) window.__pointerTrace.push({
                        type, t: performance.now(), eventTime: e.timeStamp, y: e.clientY ?? e.changedTouches?.[0]?.clientY,
                        target: e.target?.tagName, submits: window.__proof.submits, rafs: window.__proof.rafs
                    });
                }, { capture: true, passive: true });
            }
            const raf = window.requestAnimationFrame;
            window.requestAnimationFrame = callback => { window.__proof.rafs++; return raf.call(window, callback); };
            if (!globalThis.GPUQueue || !globalThis.GPUAdapter) return;
            const submit = GPUQueue.prototype.submit;
            GPUQueue.prototype.submit = function (...args) { window.__proof.submits++; return submit.apply(this, args); };
            const request = GPUAdapter.prototype.requestDevice;
            GPUAdapter.prototype.requestDevice = async function (...args) {
                const device = await request.apply(this, args);
                device.addEventListener('uncapturederror', e => window.__proof.gpuErrors.push(e.error.message));
                return device;
            };
        });
        if (mode === 'input') {
            await inputSmoke(page, url);
        } else if (mode === 'momentum') {
            await page.goto(url);
            await page.waitForFunction(() => window.__proof?.submits > 0, null, { timeout: 30000 });
            await page.waitForTimeout(1000);
            assert.deepEqual(await page.locator(selector).evaluate(c => [c.width, c.height]), [390 * dpr, 760 * dpr]);
            const beforeIdle = await page.evaluate(() => ({ submits: window.__proof.submits, rafs: window.__proof.rafs }));
            await page.waitForTimeout(600);
            const afterIdle = await page.evaluate(() => ({ submits: window.__proof.submits, rafs: window.__proof.rafs }));
            observations.push({ label: 'idle', beforeIdle, afterIdle });
            assert.deepEqual(afterIdle, beforeIdle, 'idle must not schedule or submit frames');
            const before = await page.screenshot({ path: resolve(output, 'before.png') });
            assertRenderedPng(before, 'before');
            const cdp = await context.newCDPSession(page);
            const touch = (type, y) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x: 180, y }] });
            const dispatch = [];
            const tracedTouch = async (type, y) => {
                const start = hostClock.now();
                await touch(type, y);
                dispatch.push({ type, y, start, end: hostClock.now() });
            };
            await tracedTouch('touchStart', 180);
            for (let i = 1; i <= 10; i++) {
                await tracedTouch('touchMove', 180 + 30 * i);
                await page.waitForTimeout(16);
            }
            await tracedTouch('touchEnd', 480);
            const release = await page.evaluate(() => ({ submits: window.__proof.submits, rafs: window.__proof.rafs }));
            observations.push({ label: 'release', dispatch, release });
            let momentumError;
            try {
                await page.waitForFunction(previous => window.__proof.submits > previous, release.submits, { timeout: 3000 });
            } catch (e) { momentumError = e; }
            const after = await page.screenshot({ path: resolve(output, 'after.png') });
            const changed = !before.equals(after);
            await sample('post-release');
            observations.push({ label: 'momentum', changed, postReleaseSubmit: !momentumError });
            assertRenderedPng(after, 'after');
            assert.ok(changed, 'touch pan moves rendered content');
            assert.ok(!momentumError, 'touch release continues momentum');
            assert.notEqual(await page.evaluate(() => document.activeElement?.tagName), 'TEXTAREA');
        } else if (mode === 'font-demand' || mode === 'font-demand-repeat') {
            await page.goto(url);
            await page.waitForFunction(() => window.__proof?.submits > 0, null, { timeout: 30000 });
            await page.waitForTimeout(1000);
            assert.deepEqual(await page.locator(selector).evaluate(c => [c.width, c.height]), [390 * dpr, 760 * dpr]);
            const fontRequests = () => requests.filter(r => /\/Inter-\w+\.ttf(?:\?|$)/.test(r.url));
            const before = await page.screenshot({ path: resolve(output, 'before.png') });
            assertRenderedPng(before, 'before demand');
            const initial = await sample('initial-ascii');
            assert.deepEqual(fontRequests(), [], 'ASCII-only initial scene must not eagerly fetch full Inter');
            await page.touchscreen.tap(100, 720);
            await page.waitForFunction(() => document.activeElement?.tagName === 'TEXTAREA');
            await page.keyboard.insertText('Hello ASCII');
            assert.equal(await page.locator('textarea').inputValue(), 'Hello ASCII');
            await page.waitForTimeout(600);
            await sample('ascii-edit');
            assert.deepEqual(fontRequests(), [], 'ASCII edit must not fetch full Inter');
            // U+1EC7 and U+1EBF are outside EMBEDDED_INTER_FIRST_RANGES (Latin Extended Additional).
            const payload = 'Việt Tiếng';
            const beforeDemand = await page.evaluate(() => window.__proof.submits);
            const demandStart = hostClock.now();
            await page.keyboard.press('ControlOrMeta+A');
            await page.keyboard.insertText(payload);
            assert.equal(await page.locator('textarea').inputValue(), payload);
            await page.waitForFunction(previous => window.__proof.submits > previous, beforeDemand);
            await page.keyboard.press('Enter');
            assert.equal(await page.locator('textarea').inputValue(), '');
            await page.touchscreen.tap(330, 36);
            assert.equal(await page.evaluate(() => navigator.clipboard.readText()), payload, 'actual application state received non-subset text');
            observations.push({ label: 'demand-input', payload, demandStart, beforeDemand, initialSubmits: initial.proof.submits });
            await page.waitForFunction(() => performance.getEntriesByType('resource').filter(e => /\/Inter-\w+\.ttf$/.test(e.name) && e.responseEnd > 0).length === 3, null, { timeout: 30000 });
            const faces = fontRequests().map(r => ({ file: new URL(r.url, url).pathname.split('/').pop(), status: r.status, msAfterDemand: r.ms - demandStart }));
            observations.push({ label: 'font-fetches', faces });
            assert.deepEqual(faces.map(r => r.file).sort(), ['Inter-Medium.ttf','Inter-Regular.ttf','Inter-SemiBold.ttf']);
            assert.ok(faces.every(r => r.status === 200 && r.msAfterDemand >= 0), 'three real successful demand-triggered font requests');
            const after = await page.screenshot({ path: resolve(output, 'after.png') });
            assertRenderedPng(after, 'after demand');
            assert.ok(!before.equals(after), 'sent text changes rendered scene');
        } else if (mode === 'fonts-main') {
            await page.goto(url);
            await page.waitForFunction(() => window.__proof?.submits > 0, null, { timeout: 30000 });
            // The normal text-bearing fixture may request faces that image-only proof does not.
            await page.waitForFunction(() => performance.getEntriesByType('resource').filter(e => /\/Inter-\w+\.ttf$/.test(e.name) && e.responseEnd > 0).length === 3, null, { timeout: 30000 });
            const statuses = await page.evaluate(() => performance.getEntriesByType('resource').filter(e => /\/Inter-\w+\.ttf$/.test(e.name)).map(e => e.responseStatus ?? 200));
            assert.deepEqual(statuses, [200, 200, 200]);
        } else if (mode === 'image' || mode === 'fonts') {
            await page.goto(url + '/?image-proof');
            await page.waitForFunction(() => window.__imageProof?.jpeg && window.__imageProof?.png);
            const image = await page.evaluate(() => window.__imageProof);
            assert.deepEqual(image, { jpeg: { width: 12, height: 6 }, png: { width: 12, height: 6 } });
            observations.push({ label: 'decoded-images', image });
            if (mode === 'image') {
                const cursor = () => page.evaluate(s => getComputedStyle(document.querySelector(s)).cursor, selector);
                await page.mouse.move(76, 114);
                await page.waitForFunction(s => getComputedStyle(document.querySelector(s)).cursor.includes('image-set('), selector);
                const css = await cursor();
                assert.match(css, /image-set\(url\("blob:[^"]+"\) 2(x|dppx)\) 1 2, auto$/, css);
                const size = await page.evaluate(async url => {
                    const image = new Image(); image.src = url; await image.decode();
                    return [image.naturalWidth, image.naturalHeight];
                }, css.match(/blob:[^"]+/)[0]);
                assert.deepEqual(size, [12, 6]);
                await page.mouse.move(300, 700);
                await page.waitForFunction(s => getComputedStyle(document.querySelector(s)).cursor === 'auto', selector);
                observations.push({ label: 'cursor', css, size });
            } else {
                await page.waitForFunction(() => performance.getEntriesByType('resource').filter(e => /\/Inter-\w+\.ttf$/.test(e.name) && e.responseEnd > 0).length === 3, null, { timeout: 30000 });
                const statuses = await page.evaluate(() => performance.getEntriesByType('resource').filter(e => /\/Inter-\w+\.ttf$/.test(e.name)).map(e => e.responseStatus ?? 200));
                assert.deepEqual(statuses, [200, 200, 200]);
            }
        } else throw new Error('unknown mode: ' + mode);
        const final = await sample('final');
        assert.deepEqual(final.proof.gpuErrors, []);
        assert.deepEqual(errors.filter(e => e.kind === 'pageerror'), []);
    }
} catch (e) {
    failure = { message: e.message, stack: e.stack };
    console.error(e);
} finally {
    if (page) {
        try { await sample('cleanup'); } catch (e) { errors.push({ kind: 'sample', message: e.message }); }
        try { await page.screenshot({ path: resolve(output, 'final.png'), timeout: 5000 }); } catch (e) { errors.push({ kind: 'screenshot', message: e.message }); }
    }
    await writeFile(resolve(output, 'result.json'), JSON.stringify({ mode, dpr, status: failure ? 'failed' : 'pass', failure, observations, requests, errors, scope: 'demand-triggered font diagnostic; HTTP fetch and application model, not glyph registration proof or paired performance' }, null, 2));
    try { await browser?.close(); } finally { await new Promise(done => server.close(done)); }
}
if (failure) process.exitCode = 1;
