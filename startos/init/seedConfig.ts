import { configJson } from '../fileModels/config.json'
import { sdk } from '../sdk'

export const seedConfig = sdk.setupOnInit(async (effects, kind) => {
  // Nextcloud and this package can be restored to different points in time.
  // Never reuse a restored archive age as permission to delete a document.
  if (kind === 'restore') {
    await configJson.merge(effects, {
      printedRetentionDays: 0,
      printedRetentionEpoch: `${Date.now()}-${Math.random()}`,
    })
  } else {
    await configJson.merge(effects, {})
  }
})
