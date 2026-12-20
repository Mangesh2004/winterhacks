import { existsSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import {
  CfnOutput,
  Duration,
  RemovalPolicy,
  Stack,
  type StackProps,
  aws_apigatewayv2 as apigw,
  aws_apigatewayv2_integrations as integrations,
  aws_budgets as budgets,
  aws_cloudfront as cloudfront,
  aws_cloudfront_origins as origins,
  aws_iam as iam,
  aws_lambda as lambda,
  aws_logs as logs,
  aws_neptunegraph as neptunegraph,
  aws_s3 as s3,
  aws_s3_deployment as s3deploy,
  aws_scheduler as scheduler,
  aws_scheduler_targets as schedulerTargets,
  aws_stepfunctions as sfn,
  aws_stepfunctions_tasks as tasks,
} from 'aws-cdk-lib'
import type { Construct } from 'constructs'

const here = dirname(fileURLToPath(import.meta.url))
const LAMBDA_CODE = resolve(here, '../../backend/build/lambda')
const WEB_DIST = resolve(here, '../../web/dist')
// Created by hand with `aws ssm put-parameter --type SecureString`, so the key
// never appears in code or in the CloudFormation template.
const OPENROUTER_KEY_PARAM = '/notice-map/openrouter-api-key'

const TEXT_MODEL = 'amazon.nova-lite-v1:0'
const EMBED_MODEL = 'amazon.titan-embed-text-v2:0'

export interface NoticeMapProps extends StackProps {
  ownerEmail: string
  withNeptune: boolean
}

export class NoticeMapStack extends Stack {
  constructor(scope: Construct, id: string, props: NoticeMapProps) {
    super(scope, id, props)

    if (!existsSync(LAMBDA_CODE)) {
      throw new Error('Lambda code missing: run `python scripts/build_lambda.py` in backend/ first.')
    }
    if (!existsSync(WEB_DIST)) {
      throw new Error('Web build missing: run `npm run build` in web/ first.')
    }

    // ---- Storage: original PDFs, extractions and the graph snapshot -------
    const bucket = new s3.Bucket(this, 'Data', {
      versioned: true,
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      enforceSSL: true,
      encryption: s3.BucketEncryption.S3_MANAGED,
      lifecycleRules: [{ noncurrentVersionExpiration: Duration.days(30) }],
      removalPolicy: RemovalPolicy.DESTROY,
      autoDeleteObjects: true,
    })

    // ---- Optional Neptune Analytics graph (demo window only) -------------
    let graph: neptunegraph.CfnGraph | undefined
    if (props.withNeptune) {
      graph = new neptunegraph.CfnGraph(this, 'Graph', {
        graphName: 'notice-map',
        provisionedMemory: 16, // the minimum
        replicaCount: 0,
        publicConnectivity: true, // IAM-authenticated; avoids a VPC for Lambda
        deletionProtection: false,
      })
    }

    // ---- Lambda functions --------------------------------------------------
    const code = lambda.Code.fromAsset(LAMBDA_CODE)
    const env: Record<string, string> = {
      DATA_BUCKET: bucket.bucketName,
      BEDROCK_REGION: this.region,
      TEXT_MODEL_ID: TEXT_MODEL,
      VISION_MODEL_ID: TEXT_MODEL,
      EMBED_MODEL_ID: EMBED_MODEL,
      // Bedrock quotas on this new account are zero, so models are reached
      // through OpenRouter (see backend/notice_map/llm.py).
      MODEL_PROVIDER: 'openrouter',
      OPENROUTER_KEY_PARAM,
      OWNER_EMAIL: props.ownerEmail,
      ...(graph ? { NEPTUNE_GRAPH_ID: graph.attrGraphId } : {}),
    }
    const fn = (name: string, handler: string, timeout: number, memory: number) =>
      new lambda.Function(this, name, {
        runtime: lambda.Runtime.PYTHON_3_12,
        architecture: lambda.Architecture.X86_64,
        code,
        handler,
        timeout: Duration.seconds(timeout),
        memorySize: memory,
        environment: env,
        tracing: lambda.Tracing.ACTIVE,
        logGroup: new logs.LogGroup(this, `${name}Logs`, {
          retention: logs.RetentionDays.TWO_WEEKS,
          removalPolicy: RemovalPolicy.DESTROY,
        }),
      })

    const apiFn = fn('Api', 'handlers.api.handler', 29, 1024)
    const listFn = fn('ListNew', 'handlers.pipeline.list_new', 60, 256)
    const processFn = fn('ProcessOne', 'handlers.pipeline.process_one', 300, 2048)
    const snapshotFn = fn('Snapshot', 'handlers.pipeline.snapshot', 300, 1024)
    const alertFn = fn('Alert', 'handlers.pipeline.alert', 30, 256)

    bucket.grantRead(apiFn)
    bucket.grantRead(listFn)
    bucket.grantReadWrite(processFn)
    bucket.grantReadWrite(snapshotFn)
    bucket.grantReadWrite(alertFn)

    const bedrock = new iam.PolicyStatement({
      actions: ['bedrock:InvokeModel'],
      resources: [TEXT_MODEL, EMBED_MODEL].map(
        (m) => `arn:aws:bedrock:${this.region}::foundation-model/${m}`,
      ),
    })
    apiFn.addToRolePolicy(bedrock)
    processFn.addToRolePolicy(bedrock)
    const readKey = new iam.PolicyStatement({
      actions: ['ssm:GetParameter'],
      resources: [`arn:aws:ssm:${this.region}:${this.account}:parameter${OPENROUTER_KEY_PARAM}`],
    })
    apiFn.addToRolePolicy(readKey)
    processFn.addToRolePolicy(readKey)

    if (props.ownerEmail) {
      alertFn.addToRolePolicy(
        new iam.PolicyStatement({
          actions: ['ses:SendEmail'],
          resources: [`arn:aws:ses:${this.region}:${this.account}:identity/${props.ownerEmail}`],
        }),
      )
    }
    if (graph) {
      snapshotFn.addToRolePolicy(
        new iam.PolicyStatement({
          actions: [
            'neptune-graph:ReadDataViaQuery',
            'neptune-graph:WriteDataViaQuery',
            'neptune-graph:DeleteDataViaQuery',
          ],
          resources: [graph.attrGraphArn],
        }),
      )
    }

    // ---- Ingest state machine ---------------------------------------------
    const invoke = (id: string, f: lambda.IFunction) =>
      new tasks.LambdaInvoke(this, id, { lambdaFunction: f, payloadResponseOnly: true, retryOnServiceExceptions: true })

    const processEach = new sfn.Map(this, 'ProcessEach', {
      itemsPath: sfn.JsonPath.stringAt('$.items'),
      maxConcurrency: 2, // polite to SPPU's server and to Bedrock quotas
      resultPath: '$.processed',
    }).itemProcessor(
      invoke('ProcessOneCircular', processFn).addRetry({
        maxAttempts: 2,
        interval: Duration.seconds(30),
        backoffRate: 2,
      }),
    )

    const definition = invoke('ListNewCirculars', listFn)
      .next(
        new sfn.Choice(this, 'AnythingNew')
          .when(
            sfn.Condition.numberGreaterThan('$.new', 0),
            processEach
              .next(invoke('RebuildSnapshot', snapshotFn))
              .next(invoke('AlertOnFakeWarnings', alertFn)),
          )
          .otherwise(new sfn.Succeed(this, 'NothingNew')),
      )

    const ingest = new sfn.StateMachine(this, 'Ingest', {
      definitionBody: sfn.DefinitionBody.fromChainable(definition),
      timeout: Duration.minutes(30),
      tracingEnabled: true,
    })

    new scheduler.Schedule(this, 'EveryTwoHours', {
      schedule: scheduler.ScheduleExpression.rate(Duration.hours(2)),
      target: new schedulerTargets.StepFunctionsStartExecution(ingest, {
        input: scheduler.ScheduleTargetInput.fromObject({}),
      }),
      description: 'Check SPPU public circular list for new circulars',
    })

    // ---- Public HTTP API ---------------------------------------------------
    const api = new apigw.HttpApi(this, 'HttpApi', {
      createDefaultStage: false,
      corsPreflight: {
        allowOrigins: ['*'],
        allowMethods: [apigw.CorsHttpMethod.GET, apigw.CorsHttpMethod.POST],
        allowHeaders: ['content-type'],
      },
    })
    api.addStage('PublicStage', {
      stageName: '$default',
      autoDeploy: true,
      throttle: { rateLimit: 5, burstLimit: 10 }, // caps Bedrock spend from abuse
    })
    const integration = new integrations.HttpLambdaIntegration('ApiIntegration', apiFn)
    api.addRoutes({ path: '/api/{proxy+}', methods: [apigw.HttpMethod.GET, apigw.HttpMethod.POST], integration })

    // ---- Spend guard -------------------------------------------------------
    if (props.ownerEmail) {
      new budgets.CfnBudget(this, 'Budget', {
        budget: {
          budgetName: 'notice-map',
          budgetType: 'COST',
          timeUnit: 'MONTHLY',
          budgetLimit: { amount: 20, unit: 'USD' },
        },
        notificationsWithSubscribers: [5, 10, 20].map((amount) => ({
          notification: {
            notificationType: 'ACTUAL',
            comparisonOperator: 'GREATER_THAN',
            threshold: amount,
            thresholdType: 'ABSOLUTE_VALUE',
          },
          subscribers: [{ subscriptionType: 'EMAIL', address: props.ownerEmail }],
        })),
      })
    }

    // ---- Website: static files on S3, /api/* forwarded to the HTTP API -----
    const site = new s3.Bucket(this, 'Site', {
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      enforceSSL: true,
      encryption: s3.BucketEncryption.S3_MANAGED,
      removalPolicy: RemovalPolicy.DESTROY,
      autoDeleteObjects: true,
    })
    const apiDomain = `${api.apiId}.execute-api.${this.region}.amazonaws.com`
    const cdn = new cloudfront.Distribution(this, 'Cdn', {
      comment: 'Notice Map (unofficial)',
      defaultRootObject: 'index.html',
      priceClass: cloudfront.PriceClass.PRICE_CLASS_200, // includes India edge locations
      defaultBehavior: {
        origin: origins.S3BucketOrigin.withOriginAccessControl(site),
        viewerProtocolPolicy: cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
      },
      additionalBehaviors: {
        '/api/*': {
          origin: new origins.HttpOrigin(apiDomain),
          viewerProtocolPolicy: cloudfront.ViewerProtocolPolicy.HTTPS_ONLY,
          allowedMethods: cloudfront.AllowedMethods.ALLOW_ALL,
          cachePolicy: cloudfront.CachePolicy.CACHING_DISABLED,
          originRequestPolicy: cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
        },
      },
    })
    new s3deploy.BucketDeployment(this, 'SiteFiles', {
      sources: [s3deploy.Source.asset(WEB_DIST)],
      destinationBucket: site,
      distribution: cdn,
    })

    new CfnOutput(this, 'SiteUrl', { value: `https://${cdn.distributionDomainName}` })
    new CfnOutput(this, 'ApiUrl', { value: api.apiEndpoint })
    new CfnOutput(this, 'DataBucket', { value: bucket.bucketName })
    new CfnOutput(this, 'IngestStateMachine', { value: ingest.stateMachineArn })
    if (graph) new CfnOutput(this, 'NeptuneGraphId', { value: graph.attrGraphId })
  }
}
