import boto3
import json
import csv
import os
import io

def lambda_handler(event, context):
    ec2 = boto3.client('ec2')
    s3 = boto3.client('s3')
    
    # Get bucket name from environment variables
    bucket_name = os.environ['BUCKET_NAME']
    object_key = 'default_vpcs.csv'

    # Get default VPCs
    response = ec2.describe_vpcs(
        Filters=[{'Name': 'isDefault', 'Values': ['true']}]
    )

    default_vpcs = []
    for vpc in response['Vpcs']:
        default_vpcs.append({
            'VpcId': vpc['VpcId'],
            'CidrBlock': vpc['CidrBlock'],
            'State': vpc['State'],
            'InstanceTenancy': vpc['InstanceTenancy'],
            'Tags': json.dumps(vpc.get('Tags', []))  # Convert list to string for CSV
        })

    # Write CSV to memory
    csv_buffer = io.StringIO()
    fieldnames = ['VpcId', 'CidrBlock', 'State', 'InstanceTenancy', 'Tags']
    writer = csv.DictWriter(csv_buffer, fieldnames=fieldnames)
    writer.writeheader()
    for row in default_vpcs:
        writer.writerow(row)

    # Upload CSV to S3
    s3.put_object(
        Bucket=bucket_name,
        Key=object_key,
        Body=csv_buffer.getvalue()
    )

    return {
        'statusCode': 200,
        'body': json.dumps({'message': 'CSV uploaded successfully', 'bucket': bucket_name, 'key': object_key})
    }
