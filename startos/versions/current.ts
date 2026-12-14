import { IMPOSSIBLE, VersionInfo } from '@start9labs/start-sdk'

export const current = VersionInfo.of({
  version: '0.7.0:0',
  releaseNotes: {
    en_US:
      '- Adds optional automatic cleanup of tracked, unchanged files in Printed (disabled by default).\n- Pauses and automatically rechecks the queue when Nextcloud limits requests. Explains sign-in errors in the service logs.\n- Improves WebDAV and IPP response validation, queue health checks and protection against uncertain print outcomes.\n- Adds document conversion time, memory, output and diagnostic limits, with additional regression tests.\n- Refreshes runtime dependencies and applies available security updates.',
    es_ES:
      '- Añade la limpieza automática opcional de archivos registrados y sin cambios en Printed (desactivada de forma predeterminada).\n- Cuando Nextcloud limita las solicitudes, espera y vuelve a comprobar la cola automáticamente. Explica los errores de inicio de sesión en los registros del servicio.\n- Mejora la validación de respuestas WebDAV e IPP, las comprobaciones de estado de la cola y la protección ante resultados de impresión inciertos.\n- Añade límites de tiempo, memoria, salida y diagnóstico para la conversión de documentos, con pruebas de regresión adicionales.\n- Actualiza las dependencias de ejecución y aplica las actualizaciones de seguridad disponibles.',
    de_DE:
      '- Ergänzt die optionale automatische Bereinigung erfasster, unveränderter Dateien in Printed (standardmäßig deaktiviert).\n- Wartet bei einer Begrenzung der Anfragen durch Nextcloud und prüft die Warteschlange automatisch erneut. Erläutert Anmeldefehler im Dienstprotokoll.\n- Verbessert die Prüfung von WebDAV- und IPP-Antworten, den Zustandstest der Warteschlange und den Schutz bei ungewissen Druckergebnissen.\n- Ergänzt Zeit-, Speicher-, Ausgabe- und Diagnoselimits für die Dokumentkonvertierung sowie weitere Regressionstests.\n- Aktualisiert Laufzeitabhängigkeiten und installiert verfügbare Sicherheitsupdates.',
    pl_PL:
      '- Dodaje opcjonalne automatyczne usuwanie zarejestrowanych, niezmienionych plików z Printed (domyślnie wyłączone).\n- Gdy Nextcloud ogranicza liczbę żądań, po przerwie automatycznie sprawdza kolejkę ponownie. Wyjaśnia błędy logowania w dziennikach usługi.\n- Usprawnia weryfikację odpowiedzi WebDAV i IPP, sprawdzanie stanu kolejki i ochronę przy niepewnym wyniku drukowania.\n- Dodaje limity czasu, pamięci, danych wyjściowych i diagnostycznych konwersji dokumentów oraz dodatkowe testy regresji.\n- Aktualizuje zależności środowiska uruchomieniowego i instaluje dostępne poprawki bezpieczeństwa.',
    fr_FR:
      '- Ajoute le nettoyage automatique facultatif des fichiers suivis et inchangés dans Printed (désactivé par défaut).\n- Quand Nextcloud limite les requêtes, attend avant de revérifier automatiquement la file. Explique les erreurs d’authentification dans les journaux du service.\n- Améliore la validation des réponses WebDAV et IPP, les contrôles de santé de la file et la protection en cas de résultat d’impression incertain.\n- Ajoute des limites de durée, de mémoire, de sortie et de diagnostic pour la conversion des documents, ainsi que des tests de régression supplémentaires.\n- Actualise les dépendances d’exécution et applique les mises à jour de sécurité disponibles.',
  },
  migrations: {
    up: async ({ effects }) => {},
    down: IMPOSSIBLE,
  },
})
