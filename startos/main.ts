import { uiPort as nextcloudInternalPort } from 'nextcloud-startos/startos/utils'
import { i18n } from './i18n'
import { sdk } from './sdk'
import { WORKER_USER } from './utils'

const nextcloudPackageId = 'nextcloud' as const
const nextcloudHostId = 'main' as const

export const main = sdk.setupMain(async ({ effects }) => {
  console.info(i18n('Starting Cloud Print Bridge!'))

  const nextcloudBridgeAddress = await sdk.host
    .getBridgeAddress(effects, {
      packageId: nextcloudPackageId,
      hostId: nextcloudHostId,
      internalPort: nextcloudInternalPort,
      ssl: false,
    })
    .const()

  const subcontainer = sdk.SubContainer.of(
    effects,
    { imageId: 'main' },
    sdk.Mounts.of().mountVolume({
      volume: sdk.volumes.main,
      subpath: null,
      mountpoint: '/data',
      readonly: true,
    }),
    'main',
  )

  return sdk.Daemons.of(effects).addDaemon('main', {
    subcontainer,

    exec: {
      command: sdk.useEntrypoint(),
      user: WORKER_USER,
      env: {
        ...(nextcloudBridgeAddress && {
          NEXTCLOUD_BRIDGE_ADDRESS: nextcloudBridgeAddress,
        }),
      },
    },

    ready: {
      display: i18n('Print Queue'),
      fn: () =>
        sdk.healthCheck.runHealthScript(
          ['sh', '-c', 'test -f /tmp/cloud-print-bridge.ready'],
          subcontainer,
          {
            message: () => i18n('Watching the Nextcloud print queue'),
            errorMessage: i18n(
              'Nextcloud print queue unavailable. Check the service logs for sign-in errors or rate limits.',
            ),
          },
        ),
    },

    requires: [],
  })
})
