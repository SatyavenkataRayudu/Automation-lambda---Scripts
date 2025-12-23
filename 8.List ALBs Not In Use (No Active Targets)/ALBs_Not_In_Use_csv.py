import boto3
import csv
import io
import os
from datetime import datetime

def lambda_handler(event, context):
    elbv2 = boto3.client('elbv2')
    s3 = boto3.client('s3')
    bucket_name = os.environ.get('BUCKET_NAME')  # Get bucket from env variable

    # Step 1: Get all ALBs
    alb_response = elbv2.describe_load_balancers()
    unused_albs = []

    for alb in alb_response['LoadBalancers']:
        alb_arn = alb['LoadBalancerArn']
        alb_name = alb['LoadBalancerName']

        # Step 2: Get listeners for each ALB
        listeners = elbv2.describe_listeners(LoadBalancerArn=alb_arn)['Listeners']

        # Step 3: For each listener, get rules → target groups → targets
        has_active_targets = False
        for listener in listeners:
            rules = elbv2.describe_rules(ListenerArn=listener['ListenerArn'])['Rules']
            for rule in rules:
                for action in rule['Actions']:
                    if action['Type'] == 'forward':
                        target_group_arns = []

                        if 'ForwardConfig' in action and 'TargetGroups' in action['ForwardConfig']:
                            target_group_arns = [tg['TargetGroupArn'] for tg in action['ForwardConfig']['TargetGroups']]
                        elif 'TargetGroupArn' in action:
                            target_group_arns = [action['TargetGroupArn']]

                        for tg_arn in target_group_arns:
                            target_health = elbv2.describe_target_health(TargetGroupArn=tg_arn)
                            if target_health['TargetHealthDescriptions']:
                                has_active_targets = True
                                break
                    if has_active_targets:
                        break
                if has_active_targets:
                    break
            if has_active_targets:
                break

        if not has_active_targets:
            unused_albs.append({
                'LoadBalancerName': alb_name,
                'DNSName': alb['DNSName'],
                'Scheme': alb['Scheme'],
                'VPC': alb['VpcId'],
                'CreatedTime': str(alb['CreatedTime']),
            })

    # Step 4: Write to CSV and upload to S3
    if unused_albs:
        csv_buffer = io.StringIO()
        fieldnames = ['LoadBalancerName', 'DNSName', 'Scheme', 'VPC', 'CreatedTime']
        writer = csv.DictWriter(csv_buffer, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(unused_albs)

        timestamp = datetime.utcnow().strftime('%Y%m%d-%H%M%S')
        s3_key = f"unused-albs-report-{timestamp}.csv"

        s3.put_object(Bucket=bucket_name, Key=s3_key, Body=csv_buffer.getvalue())

        return {
            'statusCode': 200,
            'body': f"{len(unused_albs)} unused ALBs found. Report saved to s3://{bucket_name}/{s3_key}"
        }
    else:
        return {
            'statusCode': 200,
            'body': "No unused ALBs found."
        }
