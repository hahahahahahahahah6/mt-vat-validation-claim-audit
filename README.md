# MT VAT claim auditor

A static auditor comparing documentation claims about Maltese VAT validation with Python source evidence. It parses source without executing it and ignores fenced Markdown blocks. Only calls to `stdnum.mt.vat.validate` or `stdnum.mt.vat.is_valid`, including imported aliases, count as evidence. Bare VAT references do not identify the subject.

Install with `python3 -m pip install .`, then run:

```sh
mt-vat-validation-claim-audit audit PATH --json --verbose
```

Findings return exit status 1; clean audits return 0, and usage or I/O errors return 2. Use `--ignore ID` to suppress a finding and `--version` to display the version. Evidence confined to tests yields medium severity for a contradicted denial; production evidence yields high severity.

Runtime uses only the Python standard library and requires Python 3.9 or newer. Run tests with `python3 -m unittest discover -s tests`; optional live checks require python-stdnum.
