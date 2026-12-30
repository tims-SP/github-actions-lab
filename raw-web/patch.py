from pathlib import Path
Path("wit").mkdir(exist_ok=True)
s=Path("raw.wit").read_text()
# Preserve original converter output. The missing encoder factory must be provided explicitly.
s=s.replace("interface default {","interface default {\n  make-encoder: func() -> text-encoder;")
Path("wit/probe.wit").write_text(s+"\nworld probe { import default; export verify: func() -> u32; }\n")
