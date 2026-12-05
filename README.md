# JAV.Guru title-filtered catalog

Public catalog metadata and page checkpoints; this is not a complete catalog. GitHub Actions attempts to refresh every 15 minutes using a best-effort public HTTP proxy pool. It stores only title/URL-filtered catalog metadata and page numbers; raw listing captures and proxy lists are not committed. All public listing titles and thumbnail URLs can be read by anyone. Keywords are not an age or content verification. HTTPS certificate validation is required; no credentials, cookies or media links are sent through public proxies. The built-in GitHub Actions token is used only for GitHub git operations, never for external proxies. The scheduler may be delayed or disabled by GitHub, and rate limits, proxy failures or changed site markup can halt progress; completion is not guaranteed. A BeamUp server polls `reviewed.json` as a public data file, validating records before use and retaining a bundled fallback.

Each run revisits the ten newest listing pages (two independent proxy attempts each), in addition to resuming older pages. This improves discovery of new releases, but delayed schedules, shifting listing pages, unavailable proxies, title filters, and source rate limits mean no guarantee of instant or complete coverage.

The workflow writes `catalog.json` as a compact, pre-screened feed after applying the collector's title/URL filters. The BeamUp service can consume this feed without repeating keyword checks. Structural URL and metadata validation remain necessary at the service boundary. Keyword matching is not age or scene verification.

## Resilience

The proxy pool draws from four public feeds with balanced sampling. Workers retire on TLS errors, 403, 429, or network faults; any already collected pages are still imported if a later worker fails or times out. The workflow retries dependency installation and git push up to three times, and stops rather than silently committing an incomplete checkpoint if tests or import fail. An empty pool logs a warning; later scheduled runs retry. These measures do not guarantee proxy availability, GitHub scheduler timing, site uptime, or successful completion.

## Verified proxy health cache

Inspired by the Vidy pool notes, recent JAV.Guru-specific proxy validation outcomes are retained for up to six hours in GitHub Actions cache, not in the public catalog. Recently successful nodes are prioritized but TLS and the target listing are revalidated in each run. Transient failures use short escalating cooldowns; 403/429 responses use longer cooldowns. No cookies, credentials, signed streams, or content data are stored in this cache. Public proxies remain unreliable and no completion or success guarantee is made.
