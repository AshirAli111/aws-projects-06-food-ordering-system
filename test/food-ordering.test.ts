import * as cdk from 'aws-cdk-lib';
import { Template } from 'aws-cdk-lib/assertions';
import { FoodOrderingStack } from '../lib/food-ordering-stack';

describe('FoodOrderingStack', () => {
  const template = Template.fromStack(new FoodOrderingStack(new cdk.App(), 'Test', { adminToken: 'test-token-123456' }));

  test('creates the Lambda, two tables and a public URL', () => {
    template.hasResourceProperties('AWS::Lambda::Function', { Runtime: 'python3.12', Handler: 'food_ordering.lambda_handler' });
    template.resourceCountIs('AWS::DynamoDB::Table', 2);
    template.hasResourceProperties('AWS::Lambda::Url', { AuthType: 'NONE' });
  });

  test('rejects a short admin token', () => {
    expect(() => new FoodOrderingStack(new cdk.App(), 'A', { adminToken: 'short' })).toThrow(/adminToken/);
  });
});
