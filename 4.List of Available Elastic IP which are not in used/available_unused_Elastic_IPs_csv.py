import boto3
import csv
import os
import io
from datetime import datetime
import json

def lambda_handler(event, context):
    ec2 = boto3.client('ec2')
    s3 = boto3.client('s3')

    # Get bucket name from environment variable
    bucket_name = os.environ.get('BUCKET_NAME')
    if not bucket_name:
        return {
            'statusCode': 400,
            'body': "Missing environment variable: BUCKET_NAME"
        }

    # Get all Elastic IPs
    response = ec2.describe_addresses()

    # Filter EIPs that are not associated
    unused_eips = []
    for eip in response['Addresses']:
        if 'AssociationId' not in eip:
            unused_eips.append({
                'PublicIp': eip.get('PublicIp'),
                'AllocationId': eip.get('AllocationId'),
                'Domain': eip.get('Domain'),
                'NetworkBorderGroup': eip.get('NetworkBorderGroup'),
                'Tags': ';'.join([f"{tag['Key']}={tag['Value']}" for tag in eip.get('Tags', [])])
            })

    # Write to CSV in memory
    csv_buffer = io.StringIO()
    writer = csv.DictWriter(csv_buffer, fieldnames=['PublicIp', 'AllocationId', 'Domain', 'NetworkBorderGroup', 'Tags'])
    writer.writeheader()
    writer.writerows(unused_eips)

    # Generate timestamped filename
    timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H-%M-%S")
    file_name = f'unused_eips_{timestamp}.csv'

    # Upload to S3
    try:
        s3.put_object(
            Bucket=bucket_name,
            Key=file_name,
            Body=csv_buffer.getvalue(),
            ContentType='text/csv'
        )
    except Exception as e:
        return {
            'statusCode': 500,
            'body': f"Error uploading to S3: {str(e)}"
        }

    return {
        'statusCode': 200,
        'body': json.dumps({'message': f"Unused EIPs report uploaded to s3://{bucket_name}/{file_name}"})
    }
