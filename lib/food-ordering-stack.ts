import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import * as dynamodb from 'aws-cdk-lib/aws-dynamodb';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as logs from 'aws-cdk-lib/aws-logs';
import * as path from 'path';

export interface FoodOrderingStackProps extends cdk.StackProps {
  /** Secret required (header x-admin-token) for admin actions. */
  adminToken: string;
}

export class FoodOrderingStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props: FoodOrderingStackProps) {
    super(scope, id, props);

    if (!props.adminToken || props.adminToken.length < 12) {
      throw new Error('adminToken is required (min 12 chars). Deploy with: -c adminToken=<your-secret>');
    }

    // Tables are retained on stack deletion to protect the data.
    const makeTable = (id: string, name: string, key: string) =>
      new dynamodb.Table(this, id, {
        tableName: name,
        partitionKey: { name: key, type: dynamodb.AttributeType.STRING },
        billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
        removalPolicy: cdk.RemovalPolicy.RETAIN,
      });
    const menu = makeTable('MenuTable', 'food-ordering-menu', 'id');
    const orders = makeTable('OrdersTable', 'food-ordering-orders', 'code');

    const fn = new lambda.Function(this, 'AppLambda', {
      functionName: 'food-ordering-lambda',
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'food_ordering.lambda_handler',
      code: lambda.Code.fromAsset(path.join(__dirname, '..', 'lambdas')),
      timeout: cdk.Duration.seconds(20),
      memorySize: 256,
      logGroup: new logs.LogGroup(this, 'AppLogGroup', {
        retention: logs.RetentionDays.ONE_MONTH,
        removalPolicy: cdk.RemovalPolicy.DESTROY,
      }),
      environment: {
        ADMIN_TOKEN: props.adminToken,
        MENU_TABLE_NAME: menu.tableName,
        ORDERS_TABLE_NAME: orders.tableName,
      },
    });
    menu.grantReadWriteData(fn);
    orders.grantReadWriteData(fn);

    const fnUrl = fn.addFunctionUrl({ authType: lambda.FunctionUrlAuthType.NONE });
    new cdk.CfnOutput(this, 'AppUrl', { value: fnUrl.url });
  }
}
