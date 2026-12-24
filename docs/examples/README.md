# Examples

Seven reproducible examples. Five design an integration; two show that the skill stops safely when the requirements are incomplete or break a documented limit.
Every file is produced by `python tools/build_examples.py` from the real pipeline, and a test fails if the committed files drift.
Sample data is illustrative. Field names in samples are invented and are not Oracle schemas.

| Example | What it shows | Result |
|---|---|---|
| [01-supplier-creation-rest](01-supplier-creation-rest/README.md) | Supplier creation through REST | design, guide, test scenarios |
| [02-ap-invoice-import-fbdi](02-ap-invoice-import-fbdi/README.md) | Accounts payable invoice import with FBDI | design, guide, test scenarios |
| [03-employee-import-hdl](03-employee-import-hdl/README.md) | Employee data import with HCM Data Loader | design, guide, test scenarios |
| [04-bi-publisher-report-to-sftp](04-bi-publisher-report-to-sftp/README.md) | BI Publisher report delivery to SFTP | design, guide, test scenarios |
| [05-employee-routing-switch](05-employee-routing-switch/README.md) | Employee change routing with a Switch | design, guide, test scenarios |
| [06-incomplete-requirements](06-incomplete-requirements/README.md) | Incomplete requirements (the skill stops and asks) | stops with questions |
| [07-unsupported-pattern](07-unsupported-pattern/README.md) | A pattern Oracle's limits do not allow (the skill stops and explains) | stops with questions |

Large contact sheets of the 24 generated ERP, HCM and SCM scenarios are in the [gallery](../gallery.md).
