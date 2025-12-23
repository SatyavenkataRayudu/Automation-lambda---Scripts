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

    # Step 1: Get all security groups
    sg_response = ec2.describe_security_groups()
    open_sg_ids = set()

    # Step 2: Identify SGs with port 80 or 443 open to the world
    for sg in sg_response['SecurityGroups']:
        for permission in sg.get('IpPermissions', []):
            from_port = permission.get('FromPort')
            to_port = permission.get('ToPort')

            if from_port in [80, 443] or to_port in [80, 443]:
                for ip_range in permission.get('IpRanges', []):
                    if ip_range.get('CidrIp') == '0.0.0.0/0':
                        open_sg_ids.add(sg['GroupId'])
                for ip_range in permission.get('Ipv6Ranges', []):
                    if ip_range.get('CidrIpv6') == '::/0':
                        open_sg_ids.add(sg['GroupId'])

    # Step 3: Find instances with those SGs
    ec2_response = ec2.describe_instances()
    vulnerable_instances = []

    for reservation in ec2_response['Reservations']:
        for instance in reservation['Instances']:
            for sg in instance.get('SecurityGroups', []):
                if sg['GroupId'] in open_sg_ids:
                    vulnerable_instances.append({
                        'InstanceId': instance['InstanceId'],
                        'PublicIp': instance.get('PublicIpAddress', ''),
                        'PrivateIp': instance.get('PrivateIpAddress', ''),
                        'SecurityGroupId': sg['GroupId'],
                        'SecurityGroupName': sg['GroupName']
                    })

    # Step 4: Write to CSV in memory
    csv_buffer = io.StringIO()
    writer = csv.DictWriter(csv_buffer, fieldnames=[
        'InstanceId', 'PublicIp', 'PrivateIp', 'SecurityGroupId', 'SecurityGroupName'
    ])
    writer.writeheader()
    writer.writerows(vulnerable_instances)

    # Step 5: Upload to S3
    timestamp = datetime.utcnow().strftime('%Y-%m-%dT%H-%M-%S')
    file_name = f'vulnerable_instances_{timestamp}.csv'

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
        'body': json.dumps({
            'message': f"Vulnerable EC2 report uploaded to s3://{bucket_name}/{file_name}",
            'count': len(vulnerable_instances)
        })
    }
