# R34 iOS simulator touch — failure classification and R35 correction (2026-12-21 CST)
- Run: https://github.com/tims-SP/github-actions-lab/actions/runs/50688504679
- Lab SHA: cae74392321580c565ad905ec96272236131de22
- Raw evidence: [R34](../runs/50688504679-1/).
- Both Rune (295c17c77be13f6477935de0b390af7b1debc760) and GPUI (610ea4b8de1c6e887f03563f067278002f41256e) pass simulator package, device cross-compile, simulator boot/install/launch/screenshot according to verification.json. Screenshot evidence is marked unreviewed in these JSON files. Neither HID tap probe ran.
- Both jobs failed at Install simulator HID client: idb-companion requires full selected Xcode 26.0; toolchain.txt records Xcode 16.4 (16F6). Both idb-install.log files contain the same unsatisfied requirement. Persistence succeeded. Classify as Lab environment failure, not upstream input failure.
- Official references: https://fbidb.io/idb/installation/ and https://github.com/actions/runner-images/blob/main/images/macos/macos-15-arm64-Readme.md.
- R35 correction: main b3d2541adb12eb236d01d5eae90a187be40dc655. Preserve original build/launch steps; explicitly select installed Xcode_26.0.app before idb setup, log selected toolchain and booted devices, assert Xcode 26.x, retain original input assertions. Workflow push trigger configured. At initial commit-run lookup no run was yet returned; verify before any retry.
- Remaining risk: switching Xcode after application launch may affect simulator service visibility or HID compatibility. No actual input verdict, physical device, GPU, resource ranking, or paired performance claim from this run. No upstream or Cavetto modifications.
