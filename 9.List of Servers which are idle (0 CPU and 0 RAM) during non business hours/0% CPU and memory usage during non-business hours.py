import boto3
import json
import datetime
import pytz

def lambda_handler(event, context):
    cloudwatch = boto3.client('cloudwatch')
    ec2 = boto3.client('ec2')

    # Define non-business hours (customize as needed)
    now = datetime.datetime.now(pytz.timezone('Asia/Kolkata'))  # adjust to your timezone
    if now.weekday() >= 5 or now.hour < 9 or now.hour >= 18:
        idle_instances = []
        reservations = ec2.describe_instances(Filters=[{
            'Name': 'instance-state-name',
            'Values': ['running']
        }])['Reservations']

        for reservation in reservations:
            for instance in reservation['Instances']:
                instance_id = instance['InstanceId']

                # Get avg CPU usage in last 15 mins
                metric = cloudwatch.get_metric_statistics(
                    Namespace='AWS/EC2',
                    MetricName='CPUUtilization',
                    Dimensions=[{'Name': 'InstanceId', 'Value': instance_id}],
                    StartTime=now - datetime.timedelta(minutes=20),
                    EndTime=now,
                    Period=300,
                    Statistics=['Average']
                )

                datapoints = metric['Datapoints']
                if not datapoints:
                    continue

                avg_cpu = datapoints[-1]['Average']
                if avg_cpu < 1.0:
                    idle_instances.append({
                        'InstanceId': instance_id,
                        'CPU_Utilization': round(avg_cpu, 2),
                        'State': instance['State']['Name'],
                        'InstanceType': instance['InstanceType']
                    })

        return {
            'statusCode': 200,
            'body': json.dumps(idle_instances, indent=2)
        }
    else:
        return {
            'statusCode': 200,
            'body': "Currently within business hours — idle check skipped."
        }
