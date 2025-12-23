import boto3
import csv
import os
import io
import json

def lambda_handler(event, context):
    ec2 = boto3.client('ec2')
    s3 = boto3.client('s3')
    
    # Read bucket name from environment variable
    bucket_name = os.environ['BUCKET_NAME']
    output_key = 'unencrypted_volumes.csv'  # S3 object key (filename)

    unencrypted_volumes = []

    # Describe all volumes
    response = ec2.describe_volumes()

    for volume in response['Volumes']:
        if not volume['Encrypted']:
            unencrypted_volumes.append({
                'VolumeId': volume['VolumeId'],
                'Size (GiB)': volume['Size'],
                'State': volume['State'],
                'AvailabilityZone': volume['AvailabilityZone'],
                'CreateTime': str(volume['CreateTime']),
                'Tags': json.dumps(volume.get('Tags', []))  # Convert tags to string
            })

    # Generate CSV in memory
    csv_buffer = io.StringIO()
    if unencrypted_volumes:
        writer = csv.DictWriter(csv_buffer, fieldnames=unencrypted_volumes[0].keys())
        writer.writeheader()
        writer.writerows(unencrypted_volumes)
    else:
        csv_buffer.write("No unencrypted volumes found")

    # Upload to S3
    s3.put_object(
        Bucket=bucket_name,
        Key=output_key,
        Body=csv_buffer.getvalue()
    )

    return {
        'statusCode': 200,
        'body': f'Successfully uploaded report to s3://{bucket_name}/{output_key}'
    }
