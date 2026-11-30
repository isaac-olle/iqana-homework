# Test layout

The test tree follows the production bounded context and its layers:

```text
tests/
├── unit/
│   ├── modules/dataset/domain/                 # pure domain rules
│   ├── modules/dataset/application/analyze/    # orchestration and agents
│   │   └── contexter/                          # context sub-domain
│   ├── modules/dataset/infrastructure/         # CSV, metrics and persistence
│   └── shared/infrastructure/                  # provider adapters
└── integration/                                # CLI and end-to-end workflow
```

The tests use the same vocabulary as `src/iqana`: domain tests do not require
infrastructure, application tests use ports and fakes, and integration tests
exercise composition and the public entry point.
