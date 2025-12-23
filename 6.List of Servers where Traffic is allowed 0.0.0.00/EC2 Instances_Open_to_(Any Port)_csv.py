import boto3
import csv
import os
import io

def lambda_handler(event, context):
    ec2 = boto3.client('ec2')
    s3 = boto3.client('s3')
    
    # Step 1: Get all security groups
    security_groups = ec2.describe_security_groups()['SecurityGroups']
    open_sg_ids = set()

    # Step 2: Find SGs that allow any inbound traffic from 0.0.0.0/0 or ::/0
    for sg in security_groups:
        for rule in sg.get('IpPermissions', []):
            for ip_range in rule.get('IpRanges', []):
                if ip_range.get('CidrIp') == '0.0.0.0/0':
                    open_sg_ids.add(sg['GroupId'])
            for ipv6_range in rule.get('Ipv6Ranges', []):
                if ipv6_range.get('CidrIpv6') == '::/0':
                    open_sg_ids.add(sg['GroupId'])

    # Step 3: Get EC2 instances with these security groups
    instances = ec2.describe_instances()
    exposed_instances = []

    for reservation in instances['Reservations']:
        for instance in reservation['Instances']:
            for sg in instance.get('SecurityGroups', []):
                if sg['GroupId'] in open_sg_ids:
                    exposed_instances.append({
                        'InstanceId': instance['InstanceId'],
                        'PrivateIpAddress': instance.get('PrivateIpAddress', ''),
                        'PublicIpAddress': instance.get('PublicIpAddress', ''),
                        'SecurityGroupId': sg['GroupId'],
                        'SecurityGroupName': sg['GroupName']
                    })

    # Step 4: Write the output to a CSV and upload to S3
    csv_buffer = io.StringIO()
    csv_writer = csv.DictWriter(csv_buffer, fieldnames=[
        'InstanceId', 'PrivateIpAddress', 'PublicIpAddress', 'SecurityGroupId', 'SecurityGroupName'
    ])
    csv_writer.writeheader()
    for item in exposed_instances:
        csv_writer.writerow(item)

    # Step 5: Upload CSV to S3
    bucket_name = os.environ.get('BUCKET_NAME')
    s3_key = 'exposed_ec2_instances.csv'  # Or make this timestamp-based for uniqueness
    
    s3.put_object(
        Bucket=bucket_name,
        Key=s3_key,
        Body=csv_buffer.getvalue()
    )

    return {
        'statusCode': 200,
        'body': f"Report uploaded to s3://{bucket_name}/{s3_key}"
    }
