import { App } from 'aws-cdk-lib'
import { NoticeMapStack } from '../lib/notice-map-stack.js'

const app = new App()
const region = app.node.tryGetContext('region') ?? 'us-east-1'

new NoticeMapStack(app, 'NoticeMap', {
  env: { account: process.env.CDK_DEFAULT_ACCOUNT, region },
  ownerEmail: app.node.tryGetContext('ownerEmail') ?? '',
  // Neptune Analytics bills by the hour while the graph exists: turn it on for
  // the demo window only (cdk deploy -c neptune=true), then redeploy without it.
  withNeptune: String(app.node.tryGetContext('neptune')) === 'true',
  description: 'Unofficial SPPU Notice Map (Winter Hacks 2026 student project)',
})
