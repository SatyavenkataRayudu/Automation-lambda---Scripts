import boto3
import csv
import json
import os
import io

def lambda_handler(event, context):
    ec2 = boto3.client('ec2')
    s3 = boto3.client('s3')
    
    bucket_name = os.environ.get('BUCKET_NAME')
    if not bucket_name:
        return {
            'statusCode': 500,
            'body': 'Environment variable BUCKET_NAME not set'
        }

    insecure_sgs = []

    response = ec2.describe_security_groups()

    for sg in response['SecurityGroups']:
        for permission in sg.get('IpPermissions', []):
            if permission.get('IpProtocol') == '-1':
                for ip_range in permission.get('IpRanges', []):
                    if ip_range.get('CidrIp') == '0.0.0.0/0':
                        insecure_sgs.append({
                            'GroupId': sg['GroupId'],
                            'GroupName': sg.get('GroupName'),
                            'Description': sg.get('Description'),
                            'VpcId': sg.get('VpcId'),
                            'Reason': 'All IPv4 traffic allowed (0.0.0.0/0)'
                        })
                for ipv6_range in permission.get('Ipv6Ranges', []):
                    if ipv6_range.get('CidrIpv6') == '::/0':
                        insecure_sgs.append({
                            'GroupId': sg['GroupId'],
                            'GroupName': sg.get('GroupName'),
                            'Description': sg.get('Description'),
                            'VpcId': sg.get('VpcId'),
                            'Reason': 'All IPv6 traffic allowed (::/0)'
                        })

    # Convert the list of insecure SGs to CSV format
    csv_buffer = io.StringIO()
    writer = csv.DictWriter(csv_buffer, fieldnames=['GroupId', 'GroupName', 'Description', 'VpcId', 'Reason'])
    writer.writeheader()
    for row in insecure_sgs:
        writer.writerow(row)

    # Generate object key (filename)
    file_name = 'insecure_security_groups.csv'

    # Upload the CSV content to S3
    s3.put_object(
        Bucket=bucket_name,
        Key=file_name,
        Body=csv_buffer.getvalue()
    )

    return {
        'statusCode': 200,
        'body': f'Report uploaded to s3://{bucket_name}/{file_name}'
    }
