import { IMPOSSIBLE, VersionInfo } from '@start9labs/start-sdk'

export const current = VersionInfo.of({
  version: '0.7.2:0',
  releaseNotes: {
    en_US: 'Requires Nextcloud 35.0.4:4 or later.',
    es_ES: 'Requiere Nextcloud 35.0.4:4 o posterior.',
    de_DE: 'Erfordert Nextcloud 35.0.4:4 oder neuer.',
    pl_PL: 'Wymaga Nextcloud 35.0.4:4 lub nowszego.',
    fr_FR: 'Nécessite Nextcloud 35.0.4:4 ou une version ultérieure.',
  },
  migrations: {
    up: async ({ effects }) => {},
    down: IMPOSSIBLE,
  },
})
