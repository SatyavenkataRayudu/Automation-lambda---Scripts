import boto3
import csv
import json
import os
import io
from datetime import datetime

def lambda_handler(event, context):
    ec2 = boto3.client('ec2')
    s3 = boto3.client('s3')

    result = []

    # Get all EC2 instances
    reservations = ec2.describe_instances()['Reservations']

    for reservation in reservations:
        for instance in reservation['Instances']:
            instance_id = instance['InstanceId']
            # Check termination protection
            attr = ec2.describe_instance_attribute(
                InstanceId=instance_id,
                Attribute='disableApiTermination'
            )

            if not attr['DisableApiTermination']['Value']:
                result.append({
                    'InstanceId': instance_id,
                    'TerminationProtection': False
                })

    # Prepare CSV in memory
    csv_buffer = io.StringIO()
    writer = csv.DictWriter(csv_buffer, fieldnames=['InstanceId', 'TerminationProtection'])
    writer.writeheader()
    writer.writerows(result)

    # Get bucket name from environment variable
    bucket_name = os.environ['BUCKET_NAME']
    # Generate a file name with timestamp
    filename = f"ec2_termination_protection_report_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.csv"

    # Upload to S3
    s3.put_object(Bucket=bucket_name, Key=filename, Body=csv_buffer.getvalue())

    return {
        'statusCode': 200,
        'body': json.dumps({'message': 'Report generated and uploaded to S3', 'file': filename})
    }
