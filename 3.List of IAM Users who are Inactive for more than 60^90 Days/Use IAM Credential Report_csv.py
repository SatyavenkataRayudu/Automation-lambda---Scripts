import boto3
import csv
from datetime import datetime, timezone, timedelta
import time
import os
import io

def lambda_handler(event, context):
    iam = boto3.client('iam')
    s3 = boto3.client('s3')

    # Get bucket name from environment variable
    bucket_name = os.environ.get('BUCKET_NAME')
    if not bucket_name:
        return {
            'statusCode': 400,
            'body': "Missing environment variable: BUCKET_NAME"
        }

    file_name = f"inactive_users_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    # Step 1: Generate Credential Report
    try:
        iam.generate_credential_report()
    except Exception as e:
        return {
            'statusCode': 500,
            'body': f"Error generating credential report: {str(e)}"
        }

    # Step 2: Wait until report is ready
    for _ in range(10):  # max 10 attempts with 2s delay
        status = iam.generate_credential_report()
        if status['State'] == 'COMPLETE':
            break
        time.sleep(2)
    else:
        return {
            'statusCode': 500,
            'body': "Credential report generation timed out"
        }

    # Step 3: Get the report
    try:
        report = iam.get_credential_report()
        report_csv = report['Content'].decode('utf-8').splitlines()
        reader = csv.DictReader(report_csv)
    except Exception as e:
        return {
            'statusCode': 500,
            'body': f"Error retrieving credential report: {str(e)}"
        }

    # Step 4: Process users
    inactive_users = []
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=60)

    for row in reader:
        username = row['user']
        if username == '<root_account>':
            continue  # Skip root

        last_used_dates = []
        for field in ['password_last_used', 'access_key_1_last_used_date', 'access_key_2_last_used_date']:
            value = row.get(field)
            if value and value not in ['N/A', 'not_supported', '']:
                try:
                    dt = datetime.strptime(value, "%Y-%m-%dT%H:%M:%S+00:00").replace(tzinfo=timezone.utc)
                    last_used_dates.append(dt)
                except Exception:
                    continue

        if not last_used_dates:
            inactive_users.append([username, ""])
        else:
            last_used = max(last_used_dates)
            if last_used < cutoff:
                inactive_users.append([username, last_used.strftime("%Y-%m-%dT%H:%M:%S+00:00")])

    # Step 5: Write CSV to memory (just UserName and LastUsed)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["UserName", "LastUsed"])
    for row in inactive_users:
        writer.writerow(row)

    # Step 6: Upload to S3
    try:
        s3.put_object(Bucket=bucket_name, Key=file_name, Body=output.getvalue())
    except Exception as e:
        return {
            'statusCode': 500,
            'body': f"Error uploading to S3: {str(e)}"
        }

    return {
        'statusCode': 200,
        'body': f"Inactive IAM user report uploaded to s3://{bucket_name}/{file_name}"
    }
