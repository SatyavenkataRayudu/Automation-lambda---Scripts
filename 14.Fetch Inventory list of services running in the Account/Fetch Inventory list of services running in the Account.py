import boto3
import json

def lambda_handler(event, context):
    inventory = {}

    # EC2
    ec2 = boto3.client('ec2')
    ec2_instances = ec2.describe_instances(Filters=[
        {'Name': 'instance-state-name', 'Values': ['pending', 'running', 'stopping', 'stopped']}
    ])
    instance_count = sum(len(r['Instances']) for r in ec2_instances['Reservations'])
    if instance_count > 0:
        inventory['EC2'] = instance_count

    # S3
    s3 = boto3.client('s3')
    s3_buckets = s3.list_buckets()
    if s3_buckets['Buckets']:
        inventory['S3'] = len(s3_buckets['Buckets'])

    # Lambda
    lambda_client = boto3.client('lambda')
    lambdas = lambda_client.list_functions()
    if lambdas['Functions']:
        inventory['Lambda'] = len(lambdas['Functions'])

    # RDS
    rds = boto3.client('rds')
    rds_instances = rds.describe_db_instances()
    if rds_instances['DBInstances']:
        inventory['RDS'] = len(rds_instances['DBInstances'])

    # IAM Users
    iam = boto3.client('iam')
    iam_users = iam.list_users()
    if iam_users['Users']:
        inventory['IAM Users'] = len(iam_users['Users'])

    # CloudFront
    cf = boto3.client('cloudfront')
    distributions = cf.list_distributions()
    if distributions.get('DistributionList', {}).get('Items'):
        inventory['CloudFront'] = len(distributions['DistributionList']['Items'])

    # SNS Topics
    sns = boto3.client('sns')
    topics = sns.list_topics()
    if topics['Topics']:
        inventory['SNS'] = len(topics['Topics'])

    # SQS Queues
    sqs = boto3.client('sqs')
    queues = sqs.list_queues()
    if queues.get('QueueUrls'):
        inventory['SQS'] = len(queues['QueueUrls'])

    return {
        'statusCode': 200,
        'body': json.dumps(inventory, indent=2)
    }
