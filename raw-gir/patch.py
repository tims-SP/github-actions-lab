from pathlib import Path
Path("wit").mkdir(exist_ok=True)
s=Path("gir-candidate.wit").read_text()
# These two capabilities are missing from the auto-projected candidate.
s=s.replace("}\nworld probe { import native; }","    file-info-for: func(self: borrow<file>) -> result<file-info, string>;\n    file-stream-view: func(self: borrow<file-input-stream>) -> input-stream;\n}\nworld probe { import native; export verify: func() -> u32; }")
Path("wit/probe.wit").write_text(s)
