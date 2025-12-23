import boto3
import ipaddress
import os
import json
import csv
from io import StringIO


def lambda_handler(event, context):
    ec2 = boto3.client('ec2')
    
    vpc_id = 'vpc-0abc1234def567890'  # Replace with your VPC ID
    
    # Get the S3 bucket name from environment variables
    bucket_name = os.environ.get('BUCKET_NAME')
    if not bucket_name:
        return {
            'statusCode': 500,
            'body': json.dumps({'error': 'BUCKET_NAME environment variable not set'}),
            'headers': {'Content-Type': 'application/json'}
        }

    # Step 1: Get all subnets in the VPC
    subnets = ec2.describe_subnets(Filters=[{'Name': 'vpc-id', 'Values': [vpc_id]}])['Subnets']

    available_ips = {}
    for subnet in subnets:
        subnet_id = subnet['SubnetId']
        cidr_block = subnet['CidrBlock']

        # Step 2: Get all assigned private IPs from ENIs
        enis = ec2.describe_network_interfaces(Filters=[{'Name': 'subnet-id', 'Values': [subnet_id]}])['NetworkInterfaces']

        assigned_ips = set()
        for eni in enis:
            for ip in eni['PrivateIpAddresses']:
                assigned_ips.add(ip['PrivateIpAddress'])

        # Step 3: Calculate all usable IPs in CIDR (exclude network/broadcast)
        subnet_network = ipaddress.ip_network(cidr_block)
        all_ips = set(str(ip) for ip in subnet_network.hosts())  # hosts() excludes network/broadcast

        # Step 4: Subtract used IPs
        available_ips[subnet_id] = sorted(all_ips - assigned_ips)

        # Upload CSV to S3
        s3 = boto3.client('s3')
        csv_buffer = StringIO()
        writer = csv.writer(csv_buffer)
        writer.writerow(['Available IPs'])
        for ip in available_ips[subnet_id]:
            writer.writerow([ip])
        s3.put_object(Bucket=bucket_name, Key=f'available_ips/{subnet_id}.csv', Body=csv_buffer.getvalue())

    return {
        'statusCode': 200,
        'body': {
            'VPCId': vpc_id,
            'AvailableIPs': available_ips
        }
    }
