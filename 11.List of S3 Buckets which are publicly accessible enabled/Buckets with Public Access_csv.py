import boto3
import json
import csv
import io
import os
from botocore.exceptions import ClientError


def lambda_handler(event, context):
    s3 = boto3.client('s3')
    public_buckets = []

    # List all buckets
    try:
        buckets = s3.list_buckets()['Buckets']
    except ClientError as e:
        return {"statusCode": 500, "body": f"Failed to list buckets: {str(e)}"}
    
    # Loop through each bucket to check for public access
    for bucket in buckets:
        bucket_name = bucket['Name']
        is_public = False

        # Check ACL, If any grant matches, the bucket is considered public.
        try:
            acl = s3.get_bucket_acl(Bucket=bucket_name)
            for grant in acl['Grants']:
                grantee = grant.get('Grantee', {})
                if grantee.get('URI') in [
                    'http://acs.amazonaws.com/groups/global/AllUsers',
                    'http://acs.amazonaws.com/groups/global/AuthenticatedUsers'
                ]:
                    is_public = True
                    break
        except ClientError as e:
            print(f"ACL check failed for {bucket_name}: {e}")

        # Check Bucket Policy
        try:
            policy = s3.get_bucket_policy(Bucket=bucket_name)
            policy_statements = json.loads(policy['Policy'])['Statement']
            for statement in policy_statements:
                if statement.get('Effect') == 'Allow' and statement.get('Principal') == '*':
                    is_public = True
                    break
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code != 'NoSuchBucketPolicy':
                print(f"Policy check failed for {bucket_name}: {e}")
        #If public, store the bucket name
        if is_public:
            public_buckets.append(bucket_name)

    # Create CSV in memory
    csv_buffer = io.StringIO()                       #Creates a CSV file in memory (not on disk)
    writer = csv.writer(csv_buffer)                  #Creates a CSV writer object
    writer.writerow(["PublicBucketName"])            #Writes a header row
    for bucket in public_buckets:                    #Writes each public bucket name to the CSV
        writer.writerow([bucket])                    #Writes the bucket name

    # Upload to S3 bucket from environment variable
    output_bucket = os.environ.get('OUTPUT_BUCKET_NAME')
    if not output_bucket:
        return {"statusCode": 500, "body": "Environment variable OUTPUT_BUCKET_NAME is not set"}

    output_key = "public-buckets.csv"

    try:
        s3.put_object(
            Bucket=output_bucket,
            Key=output_key,
            Body=csv_buffer.getvalue(),   #ou are giving the CSV text stored in memory (not from a file).
            ContentType='text/csv'
        )
    except ClientError as e:
        return {"statusCode": 500, "body": f"Failed to upload CSV: {str(e)}"}

    return {
        'statusCode': 200,
        'body': f"CSV uploaded successfully to {output_bucket}/{output_key}"
    }
