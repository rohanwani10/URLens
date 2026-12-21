# URLens 1.1.0 distribution guide

The standalone parser and the optional Python guard ship separately. The developer site is served at /developers/ by the local web application. It uses the same ESM bundle as the npm release.

## Build and validate

Use Python 3.12, uv 0.10.5 and Node.js 24 with npm. Start in the repository root.

```sh
npm ci --prefix js
npm run build --prefix js
uv run --locked verify.py
uv run --locked build_sdk.py
cd js
npm pack --pack-destination ../dist
cd ..
uv run --locked check_packages.py
uvx twine check --strict dist/urlens_parser-1.1.0-py3-none-any.whl dist/urlens_parser-1.1.0.tar.gz dist/urlens_sdk-1.1.0-py3-none-any.whl dist/urlens_sdk-1.1.0.tar.gz
```

The mandatory verification command uses committed bundles and does not require npm installation. Rebuild after changing JavaScript sources. CI compares the bundles with a clean build. The npm prepack hook rebuilds and runs the shared conformance fixtures. JavaScript uses tr46 for Unicode mapping and Punycode. The parser implements scheme, authority, IP address, path, query, fragment and serialization logic in js/src/index.js. Browser distribution must include the accompanying third-party notices.

The Python build uses uv_build to create a source distribution and a pure-Python wheel from that source for each package. The parser owns the urlens import and depends only on idna. The optional SDK adds disjoint modules to that package and depends on the corresponding parser version. Install both together in a fresh environment for guarded requests. The previous 1.0.0 SDK contained an overlapping parser.

The consumer check installs the exact wheel and tarball files into temporary projects, verifies isolation and guarded imports, compiles strict TypeScript, runs ESM and CommonJS and generates dist/SHA256SUMS. The standalone browser files are web/developers/urlens.js and NOTICES.txt. The guide also includes a runnable ESM example. The fixture suite covers the pinned data and does not guarantee identical behavior on all Unicode versions.

## Registry handoff

No public registry uploads are performed. Confirm ownership and availability of the package names, decide license terms and review bundled notices before publishing. Keep version numbers in sync across pyproject.toml, uv.lock, js/package.json, js/package-lock.json and documentation. Use a fresh dist directory for each release. Review the current distribution files and checksum manifest. Publish the parser before the optional Python SDK because of its exact version dependency. Use the tested npm tarball for npm. Never include environment files, tokens or unpublished keys in a release. The included CI workflow builds artifacts without registry credentials.
