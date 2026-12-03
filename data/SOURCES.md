# Data sources

Retrieved 2026-12-02. The official host (`datos.energia.gob.ar`) was timing out, so archived and mirrored copies were used.

| File in `raw/` | Original publisher | Copy used | SHA-256 |
|---|---|---|---|
| `produccion-pozos-no-convencional.zip` | Secretaría de Energía, Capítulo IV | https://github.com/salmiron84/dataset_bigdata (`produccin-petroleo.zip`, renamed) | `2251c51857b79e964e9c85b3d6f202981458be54e32bb0e0eeaf24086eeb8acc` |
| `fractura-adjunto-iv-2026-02-19.csv` | Secretaría de Energía, Adjunto IV | Wayback Machine snapshot 2026-02-19 06:55 UTC | `bedda0e072450847e83e5766e19b7b5d0539df397891d532f064cc0a8bb0c478` |
| `CMO-Historical-Data-Monthly.xlsx` | World Bank Pink Sheet | https://www.worldbank.org/en/research/commodity-markets | `d7a0549513bec7dc4e3d86973f9ff723082cfd045b2c4a3283b6a4088ecc4e14` |

## Checks on the production mirror

- 431,322 rows, 5,164 wells, 2006-01 to 2026-09, no duplicate well-months.
- July 2026 oil: 648,902 bbl/d from 3,730 oil-producing wells, equal to the figures published by Shale24.
- Compared with the official Wayback snapshot of 2023-12-30: all 113,030 downloaded rows are in the mirror with the same oil and gas values. That download looks incomplete, so this covers part of the history only.
- 3 rows have small negative volumes. 460 rows lack a resource subtype and 621 a well type.
- Not verified: gas for 2024-2026 against an independent source.

## Licence (open point before publishing)

A third-party repository says the Secretaría de Energía data is CC BY 4.0, but the datos.gob.ar catalogue entry queried returned "licence not specified". The mirror repository has no licence file. Until this is settled, keep `raw/` out of the public repository and publish only derived results, citing the Secretaría de Energía.

## Exact locations

- Production: `https://github.com/salmiron84/dataset_bigdata/raw/6a444316aec0ff79394b027e6fa440c06d056f28/produccin-petroleo.zip` (repository head on 2026-12-02). Save as `produccion-pozos-no-convencional.zip`.
- Frac data: `https://web.archive.org/web/20260219065512id_/http://datos.energia.gob.ar/dataset/71fa2e84-0316-4a1b-af68-7f35e41f58d7/resource/2280ad92-6ed3-403e-a095-50139863ab0d/download/datos-de-fractura-de-pozos-de-hidrocarburos-adjunto-iv-actualizacin-diaria.csv`
- Prices: the World Bank replaces this file every month, so a later download has a different checksum. The notebook cuts prices at November 2026. The World Bank may also revise past months, which would change results slightly. A Wayback copy from 2026-11-08 exists but predates the November 2026 update.
