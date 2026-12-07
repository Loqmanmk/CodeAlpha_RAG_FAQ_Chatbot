# 2. TypeScript 6 and ESLint 9 for the frontend toolchain

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

The project policy is "latest stable of everything". In December 2026 the latest releases are TypeScript 7.0 and ESLint 10, but:

- `typescript-eslint` (type-aware linting) supports TypeScript `<6.1` only.
- `eslint-plugin-jsx-a11y` (accessibility lint rules, needed for WCAG 2.2 AA) supports ESLint `<=9` only.

Using the newest versions would disable strict type-aware linting and accessibility linting.

## Decision

Use **TypeScript 6.0.x** and **ESLint 9.39.x**, the latest stable releases of the previous majors. All other frontend tools stay on their latest stable versions.

## Consequences

- Strict, type-aware and accessibility lint rules run in CI.
- Dependabot will propose the upgrade. Accept it once both plugins declare support for the newer majors.
