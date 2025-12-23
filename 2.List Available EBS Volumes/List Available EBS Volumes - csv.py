import boto3
import csv
import os
import io
import json
from datetime import datetime

ec2 = boto3.client('ec2')
s3 = boto3.client('s3')

def lambda_handler(event, context):
    # Get the S3 bucket name from environment variables
    bucket_name = os.environ.get('BUCKET_NAME')
    if not bucket_name:
        return {
            'statusCode': 500,
            'body': json.dumps({'error': 'BUCKET_NAME environment variable not set'}),
            'headers': {'Content-Type': 'application/json'}
        }

    # Describe volumes in 'available' state
    response = ec2.describe_volumes(
        Filters=[
            {
                'Name': 'status',
                'Values': ['available']
            }
        ]
    )

    volumes = []
    for volume in response['Volumes']:
        volumes.append({
            'VolumeId': volume['VolumeId'],
            'Size': volume['Size'],
            'AvailabilityZone': volume['AvailabilityZone'],
            'CreateTime': volume['CreateTime'].isoformat(),
            'Tags': ';'.join([f"{tag['Key']}={tag['Value']}" for tag in volume.get('Tags', [])])
        })

    # Write volumes to CSV in memory
    csv_buffer = io.StringIO()
    writer = csv.DictWriter(csv_buffer, fieldnames=['VolumeId', 'Size', 'AvailabilityZone', 'CreateTime', 'Tags'])
    writer.writeheader()
    writer.writerows(volumes)

    # Generate a timestamped filename
    timestamp = datetime.utcnow().strftime('%Y-%m-%dT%H-%M-%S')
    file_name = f"available_ebs_volumes_{timestamp}.csv"

    # Upload CSV to S3
    s3.put_object(
        Bucket=bucket_name,
        Key=file_name,
        Body=csv_buffer.getvalue(),
        ContentType='text/csv'
    )

    return {
        'statusCode': 200,
        'body': json.dumps({'message': f'Available EBS volumes report saved to {bucket_name}/{file_name}'}),
        'headers': {'Content-Type': 'application/json'}
    }
