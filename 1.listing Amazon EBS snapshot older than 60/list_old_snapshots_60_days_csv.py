import boto3
from datetime import datetime, timedelta
import csv
import os
import io
import json

ec2 = boto3.client('ec2')
s3 = boto3.client('s3')

def lambda_handler(event, context):
    # Get 'days' from query string or default to 60
    days = int(event.get('queryStringParameters', {}).get('days', 60))
    cutoff_date = datetime.utcnow() - timedelta(days=days)

    # Get bucket name from environment variables
    bucket_name = os.environ.get('BUCKET_NAME')
    if not bucket_name:
        return {
            'statusCode': 500,
            'body': json.dumps({'error': 'BUCKET_NAME environment variable not set'}),
            'headers': {'Content-Type': 'application/json'}
        }

    # Describe all snapshots owned by the account
    response = ec2.describe_snapshots(OwnerIds=['self'])
    filtered_snapshots = []

    for snapshot in response['Snapshots']:
        start_time = snapshot['StartTime'].replace(tzinfo=None)
        if start_time < cutoff_date:
            filtered_snapshots.append({
                'SnapshotId': snapshot['SnapshotId'],
                'StartTime': snapshot['StartTime'].isoformat(),
                'VolumeSize': snapshot['VolumeSize'],
                'Description': snapshot.get('Description', '')
            })

    # Prepare in-memory CSV
    csv_buffer = io.StringIO()
    writer = csv.DictWriter(csv_buffer, fieldnames=['SnapshotId', 'StartTime', 'VolumeSize', 'Description'])
    writer.writeheader()
    writer.writerows(filtered_snapshots)

    # Prepare filename with timestamp
    timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H-%M-%S")
    file_name = f"snapshots_{timestamp}.csv"

    # Upload CSV to S3
    s3.put_object(
        Bucket=bucket_name,
        Key=file_name,
        Body=csv_buffer.getvalue(),
        ContentType='text/csv'
    )

    return {
        'statusCode': 200,
        'body': json.dumps({'message': f'Snapshot report saved to {bucket_name}/{file_name}'}),
        'headers': {'Content-Type': 'application/json'}
    }
