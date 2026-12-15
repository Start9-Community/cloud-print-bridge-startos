import { configJson, defaultPollSeconds } from '../fileModels/config.json'
import { i18n } from '../i18n'
import { sdk } from '../sdk'

const { InputSpec, Value } = sdk

const inputSpec = InputSpec.of({
  nextcloudUsername: Value.text({
    name: i18n('Nextcloud Username'),
    description: i18n(
      'Nextcloud account used to access the Cloud Print folders.',
    ),
    required: true,
    default: null,
    masked: false,
  }),

  nextcloudAppPassword: Value.text({
    name: i18n('Nextcloud App Password'),
    description: i18n(
      'In Nextcloud, go to Personal settings → Security and create an app password for Cloud Print Bridge. Enter it here instead of your Nextcloud login password.',
    ),
    required: true,
    default: null,
    masked: true,
  }),

  printerMode: Value.select({
    name: i18n('Printer Mode'),
    description: i18n(
      '- Manual IPP URL: every job goes to the Printer IPP URL.\n- Locate Printer by UUID: every job goes to the printer with the Printer UUID, looked up on the discovery networks, so it is still found after its address changes. Run Discover Printers to learn the UUID.',
    ),
    default: 'manual',
    values: {
      manual: i18n('Manual IPP URL'),
      'uuid-discovery': i18n('Locate Printer by UUID'),
    },
  }),

  printerUrl: Value.text({
    name: i18n('Printer IPP URL'),
    description: i18n(
      'The printer address, for example ipp://192.168.1.50/ipp/print. In UUID mode this is tried first, before searching.',
    ),
    required: false,
    default: null,
    masked: false,
  }),

  printerDiscoveryCidr: Value.text({
    name: i18n('Printer Discovery Network(s)'),
    description: i18n(
      'IPv4 networks to search, separated by commas — for example 192.168.1.0/24, 10.20.30.0/24.',
    ),
    required: false,
    default: null,
    masked: false,
  }),

  printerUuid: Value.text({
    name: i18n('Printer UUID'),
    description: i18n(
      'The printer’s permanent IPP UUID, as reported by Discover Printers — for example urn:uuid:12345678-1234-1234-1234-123456789abc.',
    ),
    required: false,
    default: null,
    masked: false,
  }),

  media: Value.select({
    name: i18n('Paper Size'),
    description: i18n(
      'Every job is rendered onto this size, and the printer is asked for exactly this paper, so choose one the printer has loaded.\n- Letter: the usual size in North America\n- A4: the usual size elsewhere\n- Legal: longer than Letter, for legal documents\n- Executive: smaller than Letter\n- A5: half an A4 sheet\n- A6: half an A5 sheet\n- B5: between A5 and A4',
    ),
    default: 'na_letter_8.5x11in',
    values: {
      'na_letter_8.5x11in': i18n('Letter (8.5 x 11 in)'),
      iso_a4_210x297mm: i18n('A4 (210 x 297 mm)'),
      'na_legal_8.5x14in': i18n('Legal (8.5 x 14 in)'),
      'na_executive_7.25x10.5in': i18n('Executive (7.25 x 10.5 in)'),
      iso_a5_148x210mm: i18n('A5 (148 x 210 mm)'),
      iso_a6_105x148mm: i18n('A6 (105 x 148 mm)'),
      iso_b5_176x250mm: i18n('B5 (176 x 250 mm)'),
    },
  }),

  colorMode: Value.select({
    name: i18n('Color Mode'),
    description: i18n(
      '- Color: pages print in full color.\n- Monochrome: pages are converted to grayscale. A monochrome job is smaller, so a document too large to print in color may still fit.',
    ),
    default: 'color',
    values: {
      color: i18n('Color'),
      monochrome: i18n('Monochrome'),
    },
  }),

  sides: Value.select({
    name: i18n('Sides'),
    description: i18n(
      '- One-sided: prints on one side of each sheet.\n- Two-sided - Long Edge: prints on both sides, bound on the long edge like a book.\n- Two-sided - Short Edge: prints on both sides, bound on the short edge like a notepad.\nTwo-sided printing needs a printer that can print on both sides.',
    ),
    default: 'one-sided',
    values: {
      'one-sided': i18n('One-sided'),
      'two-sided-long-edge': i18n('Two-sided - Long Edge'),
      'two-sided-short-edge': i18n('Two-sided - Short Edge'),
    },
  }),

  copies: Value.number({
    name: i18n('Copies'),
    description: i18n(
      'Number of copies to print. Copies are submitted as separate print jobs for printer compatibility.',
    ),
    required: true,
    default: 1,
    min: 1,
    max: 99,
    step: 1,
    integer: true,
    units: null,
  }),

  printedRetentionDays: Value.number({
    name: i18n('Printed File Retention'),
    description: i18n(
      '0 keeps files indefinitely. Choose 1–3650 days to automatically remove unchanged files tracked by Cloud Print Bridge in Printed, measured from successful archiving. Enabling or shortening retention can remove already eligible tracked files. Untracked files are kept. Nextcloud trash settings determine whether deletion is permanent.',
    ),
    required: true,
    default: 0,
    min: 0,
    max: 3650,
    step: 1,
    integer: true,
    units: i18n('days'),
  }),

  pollSeconds: Value.number({
    name: i18n('Polling Interval'),
    description: i18n(
      'How often to check the Nextcloud Inbox for new print jobs.',
    ),
    required: true,
    default: defaultPollSeconds,
    min: 5,
    max: 3600,
    step: 5,
    integer: true,
    units: i18n('seconds'),
  }),
})

export const configure = sdk.Action.withInput(
  'configure',
  {
    name: i18n('Configure Cloud Print Bridge'),
    description: i18n('Set Nextcloud and printer connection settings.'),
    warning: null,
    allowedStatuses: 'any',
    group: null,
    visibility: 'enabled',
  },

  inputSpec,

  async () => {
    const config = await configJson.read().once()
    if (!config) return {}

    // Omit unconfigured required text prefills; optional text uses null.
    // The on-disk config retains its existing string format for the worker.
    return {
      nextcloudUsername: config.nextcloudUsername || undefined,
      nextcloudAppPassword: config.nextcloudAppPassword || undefined,
      printerMode: config.printerMode,
      printerUrl: config.printerUrl || null,
      printerDiscoveryCidr: config.printerDiscoveryCidr || null,
      printerUuid: config.printerUuid || null,
      media: config.media,
      colorMode: config.colorMode,
      sides: config.sides,
      copies: config.copies,
      printedRetentionDays: config.printedRetentionDays,
      pollSeconds: config.pollSeconds,
    }
  },

  async ({ effects, input }) => {
    const config = {
      ...input,
      printerUrl: input.printerUrl?.trim() ?? '',
      printerDiscoveryCidr: input.printerDiscoveryCidr?.trim() ?? '',
      printerUuid: input.printerUuid?.trim() ?? '',
    }

    if (config.printerUrl && !/^ipps?:\/\/./.test(config.printerUrl))
      throw new Error(i18n('Printer IPP URL must begin with ipp:// or ipps://'))

    if (config.printerMode === 'uuid-discovery' && !config.printerDiscoveryCidr)
      throw new Error(
        i18n('Locating a printer by UUID needs at least one discovery network'),
      )

    await configJson.merge(effects, config)
  },
)
