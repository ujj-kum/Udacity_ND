#!/bin/bash

# Stop the script if a command fails, an unset variable is used, or a pipeline fails.
# This prevents later AWS commands from running after an earlier deployment step fails.
set -euo pipefail

# ---------------------------------------------------------------------------
# 1. AWS AUTHENTICATION AND DEPLOYMENT VARIABLES
# ---------------------------------------------------------------------------

# Do not hard-code AWS credentials in this file.
# Prefer an IAM role (when running on AWS) or configure a local AWS CLI profile
# using `aws configure` / AWS IAM Identity Center.
# If credentials are already configured in your environment, these exports
# are unnecessary. Never commit access keys or session tokens to Git.
# export AWS_ACCESS_KEY_ID="..."
# export AWS_SECRET_ACCESS_KEY="..."
# export AWS_SESSION_TOKEN="..."   # Required only for temporary credentials.

# Select the AWS region in which all regional resources will be created.
AWS_REGION="us-east-1"

# Ask AWS STS who the currently authenticated AWS identity belongs to.
# `get-caller-identity` returns the account ID, user/role ARN, and user ID.
# `--query Account` extracts only the AWS account ID.
# `--output text` prints it as plain text so it can be used in shell variables.
AWS_ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account \
  --output text)

# Name of the Amazon Elastic Container Registry (ECR) repository.
ECR_REPO="beans-api"

# Name of the ECS cluster that will contain the service.
CLUSTER="beans-api-cluster"

# Name of the ECS service that will keep the desired number of tasks running.
SERVICE="beans-api-service"

# ---------------------------------------------------------------------------
# 2. CREATE THE ECR REPOSITORY
# ---------------------------------------------------------------------------

# Create a private ECR repository to store the Beans API Docker image.
# The repository is created in the selected AWS region.
# Note: this command fails if the repository already exists. For a reusable
# deployment script, handle RepositoryAlreadyExistsException or check first.
aws ecr create-repository \
  --repository-name "$ECR_REPO" \
  --region "$AWS_REGION"

# ---------------------------------------------------------------------------
# 3. AUTHENTICATE DOCKER WITH AMAZON ECR
# ---------------------------------------------------------------------------

# Request a temporary Docker login password from ECR for this AWS region.
# `get-login-password` writes the password to standard output.
# The pipe (`|`) sends that password directly to `docker login`.
# `--username AWS` is the username required by ECR.
# `--password-stdin` avoids putting the password directly in the command line.
# The registry address is specific to your AWS account and region.
aws ecr get-login-password --region "$AWS_REGION" \
  | docker login \
      --username AWS \
      --password-stdin \
      "$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com"

# ---------------------------------------------------------------------------
# 4. BUILD, TAG, AND PUSH THE DOCKER IMAGE
# ---------------------------------------------------------------------------

# Build a Docker image from the Dockerfile in the current directory.
# `-t beans-api` assigns the local image the name beans-api:latest.
docker build -t "$ECR_REPO" .

# Add an ECR-qualified tag to the image.
# Docker tags identify the destination registry, repository, and image version.
# `latest` is a tag name; it is not an automatic guarantee that an image is new.
docker tag "$ECR_REPO:latest" \
  "$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$ECR_REPO:latest"

# Upload the tagged image layers and manifest from the local Docker engine to ECR.
# ECS will later pull this image when it starts a task.
docker push \
  "$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$ECR_REPO:latest"

# ---------------------------------------------------------------------------
# 5. CREATE THE ECS CLUSTER
# ---------------------------------------------------------------------------

# Create the logical ECS cluster that will group and manage the Beans API service.
# Fargate tasks run in this cluster even though AWS manages the underlying servers.
# This command fails if a cluster with this name already exists.
aws ecs create-cluster \
  --cluster-name "$CLUSTER" \
  --region "$AWS_REGION"

# ---------------------------------------------------------------------------
# 6. CREATE THE ECS TASK EXECUTION IAM ROLE
# ---------------------------------------------------------------------------

# Create an IAM role that ECS tasks can assume.
# The trust policy allows the ECS Tasks service principal to call sts:AssumeRole.
# The role is used by the ECS/Fargate agent for operations such as pulling
# private ECR images and sending logs to CloudWatch.
# This command fails if the role already exists.
aws iam create-role \
  --role-name ecsTaskExecutionRole \
  --assume-role-policy-document \
  '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ecs-tasks.amazonaws.com"},"Action":"sts:AssumeRole"}]}'

# Attach AWS's managed task execution policy to the role.
# This policy grants the standard permissions needed to pull ECR images
# and publish container logs to CloudWatch Logs.
aws iam attach-role-policy \
  --role-name ecsTaskExecutionRole \
  --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy

# ---------------------------------------------------------------------------
# 7. CREATE THE CLOUDWATCH LOG GROUP
# ---------------------------------------------------------------------------

# Create a CloudWatch Logs log group for the ECS task's application logs.
# The task definition must also configure a awslogs log driver that points
# to this exact log group and region.
# This command fails if the log group already exists.
aws logs create-log-group \
  --log-group-name /ecs/beans-api \
  --region "$AWS_REGION"

# ---------------------------------------------------------------------------
# 8. RENDER AND REGISTER THE ECS TASK DEFINITION
# ---------------------------------------------------------------------------

# Replace the ${AWS_ACCOUNT_ID} and ${AWS_REGION} placeholders in the template
# file `task-definition.json` with the real account ID and region.
# The rendered JSON is written to `task-definition-rendered.json`.
# The template should define the Fargate-compatible task, container image,
# CPU/memory, port mapping, execution role, task role (if needed), and log config.
sed \
  -e "s/\${AWS_ACCOUNT_ID}/$AWS_ACCOUNT_ID/g" \
  -e "s/\${AWS_REGION}/$AWS_REGION/g" \
  task-definition.json > task-definition-rendered.json

# Register the rendered task definition with ECS.
# ECS stores a new revision of the task definition family (for example,
# beans-api:1). The service will use this registered definition to launch tasks.
aws ecs register-task-definition \
  --cli-input-json file://task-definition-rendered.json \
  --region "$AWS_REGION"

# ---------------------------------------------------------------------------
# 9. FIND THE DEFAULT VPC AND A DEFAULT SUBNET
# ---------------------------------------------------------------------------

# Find the default VPC in the selected AWS region.
# A VPC is the isolated virtual network in which the Fargate task will run.
# The query selects the first matching VPC ID.
VPC_ID=$(aws ec2 describe-vpcs \
  --filters "Name=isDefault,Values=true" \
  --query "Vpcs[0].VpcId" \
  --output text \
  --region "$AWS_REGION")

# Find one default subnet belonging to that VPC.
# A subnet is a range of IP addresses inside the VPC.
# This script selects only one subnet; production services commonly use
# subnets in at least two Availability Zones for higher availability.
SUBNET_ID=$(aws ec2 describe-subnets \
  --filters \
    "Name=vpc-id,Values=$VPC_ID" \
    "Name=default-for-az,Values=true" \
  --query "Subnets[0].SubnetId" \
  --output text \
  --region "$AWS_REGION")

# ---------------------------------------------------------------------------
# 10. FIND OR CREATE THE ECS TASK SECURITY GROUP
# ---------------------------------------------------------------------------

# Look for a security group named beans-api-sg in the selected VPC.
# A security group acts as a virtual firewall for the task's network interface.
SG_ID=$(aws ec2 describe-security-groups \
  --filters \
    "Name=group-name,Values=beans-api-sg" \
    "Name=vpc-id,Values=$VPC_ID" \
  --query "SecurityGroups[0].GroupId" \
  --output text \
  --region "$AWS_REGION")

# If AWS returned "None", no matching security group was found.
if [ "$SG_ID" = "None" ]; then

  # Create the security group in the selected VPC and capture its ID.
  SG_ID=$(aws ec2 create-security-group \
    --group-name beans-api-sg \
    --description "Security group for Beans API ECS service" \
    --vpc-id "$VPC_ID" \
    --query GroupId \
    --output text \
    --region "$AWS_REGION")

  # Allow inbound TCP traffic to port 8000 from any IPv4 address.
  # This makes the task port publicly reachable when the task has a public IP.
  # For production, prefer an Application Load Balancer and restrict direct
  # task ingress rather than exposing the application port to 0.0.0.0/0.
  aws ec2 authorize-security-group-ingress \
    --group-id "$SG_ID" \
    --protocol tcp \
    --port 8000 \
    --cidr 0.0.0.0/0 \
    --region "$AWS_REGION"
fi

# Print the security group and subnet IDs selected by the script.
echo "Using SG: $SG_ID  Subnet: $SUBNET_ID"

# ---------------------------------------------------------------------------
# 11. CREATE OR UPDATE THE ECS SERVICE
# ---------------------------------------------------------------------------

# Check whether the named ECS service currently has ACTIVE status.
# If the service does not exist, the query commonly returns "None".
SERVICE_STATUS=$(aws ecs describe-services \
  --cluster "$CLUSTER" \
  --services "$SERVICE" \
  --query "services[0].status" \
  --output text \
  --region "$AWS_REGION")

# If the service already exists and is ACTIVE, update it to use the task
# definition family named beans-api. ECS resolves that family to its latest
# ACTIVE revision. For deterministic deployments, use the exact revision ARN
# returned by register-task-definition instead.
if [ "$SERVICE_STATUS" = "ACTIVE" ]; then
  aws ecs update-service \
    --cluster "$CLUSTER" \
    --service "$SERVICE" \
    --task-definition beans-api \
    --region "$AWS_REGION"

else

  # Otherwise, create a new ECS service.
  # `--desired-count 1` asks ECS to keep one task running initially.
  # `--launch-type FARGATE` tells ECS to use serverless Fargate compute.
  # `awsvpc` networking gives each task its own elastic network interface.
  # The task is placed in the selected subnet and attached to the selected
  # security group. `assignPublicIp=ENABLED` requests a public IP address.
  aws ecs create-service \
    --cluster "$CLUSTER" \
    --service-name "$SERVICE" \
    --task-definition beans-api \
    --desired-count 1 \
    --launch-type FARGATE \
    --network-configuration \
      "awsvpcConfiguration={subnets=[$SUBNET_ID],securityGroups=[$SG_ID],assignPublicIp=ENABLED}" \
    --region "$AWS_REGION"
fi

# ---------------------------------------------------------------------------
# 12. REGISTER THE ECS SERVICE AS A SCALABLE TARGET
# ---------------------------------------------------------------------------

# Tell Application Auto Scaling that it is allowed to change the ECS service's
# desired task count.
# `service/$CLUSTER/$SERVICE` uniquely identifies the ECS service.
# The scalable dimension is the service's DesiredCount.
# The service may scale between a minimum of 1 and a maximum of 4 tasks.
aws application-autoscaling register-scalable-target \
  --service-namespace ecs \
  --resource-id "service/$CLUSTER/$SERVICE" \
  --scalable-dimension ecs:service:DesiredCount \
  --min-capacity 1 \
  --max-capacity 4 \
  --region "$AWS_REGION"

# ---------------------------------------------------------------------------
# 13. CREATE THE SCALE-OUT POLICY
# ---------------------------------------------------------------------------

# Create a Step Scaling policy that adds one task when its CloudWatch alarm
# enters ALARM state with a metric value above the configured threshold.
# `ChangeInCapacity` means the adjustment is an absolute change in task count.
# A lower metric bound of 0 means this adjustment applies when the alarm
# breaches above its threshold (positive breach magnitude).
# Cooldown 60 seconds helps prevent repeated scale-out actions too quickly.
# The returned PolicyARN is saved for use as the CloudWatch alarm action.
SCALE_OUT_ARN=$(aws application-autoscaling put-scaling-policy \
  --policy-name beans-api-scale-out \
  --service-namespace ecs \
  --resource-id "service/$CLUSTER/$SERVICE" \
  --scalable-dimension ecs:service:DesiredCount \
  --policy-type StepScaling \
  --step-scaling-policy-configuration \
  '{"AdjustmentType":"ChangeInCapacity","StepAdjustments":[{"MetricIntervalLowerBound":0,"ScalingAdjustment":1}],"Cooldown":60}' \
  --query PolicyARN \
  --output text \
  --region "$AWS_REGION")

# ---------------------------------------------------------------------------
# 14. CREATE THE SCALE-IN POLICY
# ---------------------------------------------------------------------------

# Create a Step Scaling policy that removes one task when its CloudWatch alarm
# enters ALARM state with CPU below the low-CPU threshold.
# `MetricIntervalUpperBound: 0` represents a negative breach interval.
# `ScalingAdjustment: -1` reduces the desired task count by one.
# A longer 300-second cooldown helps avoid removing capacity too aggressively.
# The scalable target's minimum capacity of 1 prevents scaling below one task.
SCALE_IN_ARN=$(aws application-autoscaling put-scaling-policy \
  --policy-name beans-api-scale-in \
  --service-namespace ecs \
  --resource-id "service/$CLUSTER/$SERVICE" \
  --scalable-dimension ecs:service:DesiredCount \
  --policy-type StepScaling \
  --step-scaling-policy-configuration \
  '{"AdjustmentType":"ChangeInCapacity","StepAdjustments":[{"MetricIntervalUpperBound":0,"ScalingAdjustment":-1}],"Cooldown":300}' \
  --query PolicyARN \
  --output text \
  --region "$AWS_REGION")

# ---------------------------------------------------------------------------
# 15. CREATE THE HIGH-CPU CLOUDWATCH ALARM
# ---------------------------------------------------------------------------

# Create a CloudWatch alarm for the ECS service's average CPU utilization.
# The metric is CPUUtilization in the AWS/ECS namespace.
# ClusterName and ServiceName identify the ECS service whose CPU is measured.
# Average calculates the average across the metric samples.
# A 60-second period and one evaluation period mean one breaching period
# is sufficient to put the alarm into ALARM state.
# If average CPU is greater than 70%, invoke the scale-out policy.
aws cloudwatch put-metric-alarm \
  --alarm-name beans-api-cpu-high \
  --metric-name CPUUtilization \
  --namespace AWS/ECS \
  --dimensions \
    Name=ClusterName,Value="$CLUSTER" \
    Name=ServiceName,Value="$SERVICE" \
  --statistic Average \
  --period 60 \
  --threshold 70 \
  --comparison-operator GreaterThanThreshold \
  --evaluation-periods 1 \
  --alarm-actions "$SCALE_OUT_ARN" \
  --region "$AWS_REGION"

# ---------------------------------------------------------------------------
# 16. CREATE THE LOW-CPU CLOUDWATCH ALARM
# ---------------------------------------------------------------------------

# Create a second alarm to detect low CPU utilization.
# If average CPU is below 10% for five consecutive evaluation periods,
# invoke the scale-in policy to remove one task.
# With a 60-second period and five evaluation periods, this requires
# approximately five minutes of low CPU data before scaling in.
aws cloudwatch put-metric-alarm \
  --alarm-name beans-api-cpu-low \
  --metric-name CPUUtilization \
  --namespace AWS/ECS \
  --dimensions \
    Name=ClusterName,Value="$CLUSTER" \
    Name=ServiceName,Value="$SERVICE" \
  --statistic Average \
  --period 60 \
  --threshold 10 \
  --comparison-operator LessThanThreshold \
  --evaluation-periods 5 \
  --alarm-actions "$SCALE_IN_ARN" \
  --region "$AWS_REGION"

# Print a completion message after all preceding commands have succeeded.
# This message does not itself verify that the task reached RUNNING state
# or that the HTTP endpoint is healthy; use a deployment waiter and test.sh.
echo "Deployment commands completed. Run test.sh to verify the endpoint."
