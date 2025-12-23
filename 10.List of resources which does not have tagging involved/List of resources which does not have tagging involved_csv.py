import boto3
import json
import csv
import os
from io import StringIO
from datetime import datetime

def lambda_handler(event, context):
    tag_client = boto3.client('resourcegroupstaggingapi')
    s3_client = boto3.client('s3')
    
    bucket_name = os.environ.get('BUCKET_NAME')
    if not bucket_name:
        return {
            'statusCode': 400,
            'body': json.dumps("Missing environment variable: BUCKET_NAME")
        }

    resources_without_tags = []

    # Get all resources
    paginator = tag_client.get_paginator('get_resources')
    page_iterator = paginator.paginate(ResourcesPerPage=50)

    for page in page_iterator:
        for resource in page['ResourceTagMappingList']:
            arn = resource['ResourceARN']
            tags = resource.get('Tags', [])

            if not tags:
                resources_without_tags.append(arn)

    # Convert to CSV
    csv_buffer = StringIO()
    writer = csv.writer(csv_buffer)
    writer.writerow(['UntaggedResourceARN'])  # CSV header
    for arn in resources_without_tags:
        writer.writerow([arn])

    # Create a file name with timestamp
    timestamp = datetime.utcnow().strftime('%Y-%m-%d_%H-%M-%S')
    file_name = f"untagged_resources_{timestamp}.csv"

    # Upload CSV to S3
    s3_client.put_object(
        Bucket=bucket_name,
        Key=file_name,
        Body=csv_buffer.getvalue()
    )

    return {
        'statusCode': 200,
        'body': json.dumps({
            "UntaggedResourcesCount": len(resources_without_tags),
            "S3File": f"s3://{bucket_name}/{file_name}"
        }, indent=2)
    }
