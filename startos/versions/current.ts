import { IMPOSSIBLE, VersionInfo } from '@start9labs/start-sdk'

export const current = VersionInfo.of({
  version: '0.6.1:0',
  releaseNotes: {
    en_US:
      'Retries temporary printer connection failures before job submission without resubmitting uncertain print jobs.',
    es_ES:
      'Reintenta las conexiones temporales fallidas con la impresora sin reenviar trabajos de resultado incierto.',
    de_DE:
      'Wiederholt vorübergehend fehlgeschlagene Druckerverbindungen, ohne Druckaufträge mit ungewissem Ergebnis erneut zu senden.',
    pl_PL:
      'Ponawia tymczasowo nieudane połączenia z drukarką bez ponownego wysyłania zadań o niepewnym wyniku.',
    fr_FR:
      'Réessaie les connexions temporairement défaillantes à l’imprimante sans renvoyer les travaux au résultat incertain.',
  },
  migrations: {
    up: async ({ effects }) => {},
    down: IMPOSSIBLE,
  },
})
