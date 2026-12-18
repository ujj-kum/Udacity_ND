# Complete Explanation of `deploy.sh` — AWS ECS Fargate Deployment

This document preserves the complete explanation of the supplied `deploy.sh` script, including the deployment architecture, command-by-command explanation, AWS concepts, scaling behavior, important caveats, and a fully commented version of the Bash script.

---

## 1. What does `deploy.sh` do?

`deploy.sh` is an **AWS ECS Fargate deployment automation script**. Its purpose is to deploy the Beans Disease Classification FastAPI application to AWS and configure automatic scaling based on CPU utilization.

The script performs these main tasks:

1. **AWS Authentication** — Connect to the AWS account.
2. **ECR Setup** — Create a repository to store the Docker image.
3. **Docker Build & Push** — Build the image and upload it to ECR.
4. **ECS Cluster** — Create the cluster that groups ECS services and tasks.
5. **IAM & CloudWatch** — Configure permissions and log storage.
6. **Task Definition** — Register the container configuration with ECS.
7. **ECS Service** — Run the application on AWS Fargate.
8. **Auto Scaling** — Increase or decrease the number of tasks based on CPU utilization.

## 2. Deployment architecture

The deployment flow is:

```text
             Your Local Machine
                    |
              docker build
                    |
                    v
              Docker Image
                    |
                    v
             AWS ECR Repository
                    |
                    v
               AWS ECS
                    |
              ECS Cluster
                    |
              ECS Service
                    |
                    v
             AWS Fargate
                    |
             Beans API Container
                    |
               Port 8000
                    |
             FastAPI Application

                    |
             CloudWatch Metrics
                    |
               CPU Alarms
                    |
             Auto Scaling
                    |
             1 to 4 Tasks
```

### Important AWS components and their responsibilities

| Component | Responsibility |
|---|---|
| ECR (Elastic Container Registry) | Stores Docker images. |
| ECS (Elastic Container Service) | Orchestrates and manages containers. |
| Fargate | Provides serverless compute for running containers; AWS manages the underlying server infrastructure. |
| Task Definition | Describes how a container/task should run, including image, CPU, memory, ports, roles and logs. |
| ECS Service | Maintains the desired number of running tasks. |
| CloudWatch | Collects metrics and logs, and evaluates alarms. |
| Application Auto Scaling | Adjusts the ECS service's desired task count. |
| IAM | Controls which AWS identities and services are allowed to perform actions. |
| VPC | Provides the isolated virtual network in which tasks run. |
| Subnet | Provides an IP address range within a VPC. |
| Security Group | Acts as a virtual firewall for network interfaces. |

**Key distinction:** ECR stores the image; ECS manages the tasks; Fargate supplies the compute; the Task Definition describes the task; the Service maintains the desired task count; CloudWatch monitors; Application Auto Scaling changes the desired count.

---

## 3. Complete command-by-command explanation

### Section 1: AWS authentication and variables

The original script begins with:

```bash
export AWS_ACCESS_KEY_ID=""
export AWS_SECRET_ACCESS_KEY=""
export AWS_SESSION_TOKEN=""

AWS_REGION=us-east-1
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
ECR_REPO=beans-api
CLUSTER=beans-api-cluster
SERVICE=beans-api-service
```

#### AWS credentials

| Variable | Purpose |
|---|---|
| `AWS_ACCESS_KEY_ID` | Access key identifying the AWS credentials. |
| `AWS_SECRET_ACCESS_KEY` | Secret key associated with the access key. |
| `AWS_SESSION_TOKEN` | Required when using temporary credentials, such as some assumed-role or federated sessions. |

Do not leave the credentials empty and expect those exports to authenticate. Do not hard-code credentials in the script or commit them to Git. Prefer an IAM role when running on AWS, or configure a local AWS CLI profile / IAM Identity Center session. If credentials are already configured in the environment or AWS CLI profile, these exports are unnecessary.

#### Region

```bash
AWS_REGION=us-east-1
```

Selects the AWS region in which regional resources will be created. ECR, ECS, CloudWatch Logs, EC2 networking resources and CloudWatch alarms in this script are addressed in this region.

#### AWS account ID

```bash
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
```

- `aws sts get-caller-identity` asks AWS Security Token Service which identity is currently authenticated.
- `--query Account` extracts only the AWS account ID from the response.
- `--output text` prints a plain-text value instead of JSON.
- `$(...)` is Bash command substitution: the command output is assigned to the variable.

Example:

```text
AWS_ACCOUNT_ID=123456789012
```

#### Resource names

```bash
ECR_REPO=beans-api
CLUSTER=beans-api-cluster
SERVICE=beans-api-service
```

These variables centralize the ECR repository, ECS cluster and ECS service names used by later commands.

### Section 2: Create the ECR repository

```bash
aws ecr create-repository --repository-name $ECR_REPO --region $AWS_REGION
```

**ECR** means Elastic Container Registry. It is AWS's managed container image registry. It serves a role similar to Docker Hub, but integrates directly with AWS services such as ECS.

This command creates a private ECR repository named `beans-api` in `us-east-1`. The Docker image will be pushed here, and ECS/Fargate will later pull it from here when starting tasks.

The command fails if the repository already exists. A reusable deployment script should first check for the repository or handle the `RepositoryAlreadyExistsException` response.

### Section 3: Authenticate Docker with ECR

```bash
aws ecr get-login-password --region $AWS_REGION \
  | docker login --username AWS --password-stdin \
    $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com
```

This command has two parts connected by a pipe (`|`).

- `aws ecr get-login-password --region ...` requests a temporary Docker registry password from ECR for the selected region.
- `|` sends the first command's standard output to the next command's standard input.
- `docker login` authenticates the local Docker client to the registry.
- `--username AWS` is the username expected by ECR.
- `--password-stdin` reads the password from standard input instead of putting it directly in the command arguments.
- `$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com` is the registry endpoint for this account and region.

The pipe avoids manually copying the password and is safer than passing it as a command-line argument.

### Section 4: Build, tag and push the Docker image

#### Build

```bash
docker build -t $ECR_REPO .
```

- `docker build` builds a Docker image using the Dockerfile and build context.
- `-t` assigns a name/tag to the image.
- `$ECR_REPO` is `beans-api`, so the local image is tagged as `beans-api:latest` by default.
- `.` means the current directory is the Docker build context. Docker can use files in this context when processing the Dockerfile.

#### Tag

```bash
docker tag $ECR_REPO:latest \
  $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$ECR_REPO:latest
```

This does not rebuild the image. It adds another tag to the existing local image. The new tag includes the ECR registry address, repository and tag, so Docker knows where the image is intended to be pushed.

Example:

```text
123456789012.dkr.ecr.us-east-1.amazonaws.com/beans-api:latest
```

`latest` is just a tag name. It does not inherently guarantee that the image is the newest build. For repeatable deployments, immutable version tags such as a Git commit SHA or release number are preferable.

#### Push

```bash
docker push \
  $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$ECR_REPO:latest
```

Uploads the tagged image's layers and manifest from the local Docker engine to ECR. ECS will later pull this image when it starts a task.

**Important:** At this stage, the container has not been started on AWS. Only the Docker image has been uploaded to ECR.

### Section 5: Create the ECS cluster

```bash
aws ecs create-cluster --cluster-name $CLUSTER --region $AWS_REGION
```

Creates an ECS cluster named `beans-api-cluster`.

An ECS cluster is a logical grouping used to manage ECS services and tasks. Fargate tasks are associated with an ECS cluster even though AWS manages the underlying compute servers.

Conceptually:

```text
beans-api-cluster
       |
       +-- beans-api-service
                 |
                 +-- Beans API tasks
```

This command fails if the cluster already exists. A repeatable deployment script should check for an existing cluster before creating it.

### Section 6: Create the ECS task execution IAM role

The first command creates the role:

```bash
aws iam create-role \
  --role-name ecsTaskExecutionRole \
  --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ecs-tasks.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
```

IAM stands for Identity and Access Management. This command creates an IAM role named `ecsTaskExecutionRole`.

The JSON is a **trust policy**. It defines who is allowed to assume the role:

- `Version`: IAM policy language version.
- `Statement`: List of policy statements.
- `Effect: Allow`: Allow the specified action.
- `Principal`: Identifies the entity allowed to assume the role.
- `Service: ecs-tasks.amazonaws.com`: The ECS Tasks service is the trusted service principal.
- `Action: sts:AssumeRole`: Allows that service to assume the role.

The next command attaches an AWS-managed policy:

```bash
aws iam attach-role-policy \
  --role-name ecsTaskExecutionRole \
  --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
```

`AmazonECSTaskExecutionRolePolicy` grants the standard permissions the ECS/Fargate agent needs for operations such as pulling private images from ECR and publishing container logs to CloudWatch Logs.

**Execution role versus task role:**

- **Task Execution Role:** Used by the ECS/Fargate agent for actions such as pulling the image and sending logs.
- **Task Role:** Used by the application code running inside the container to call AWS services.

If the FastAPI application itself needs to access S3, SQS, Secrets Manager or another AWS service, configure an appropriate Task Role with least-privilege permissions. The execution role alone does not automatically give application code those permissions.

The `create-role` command fails if the role already exists. A repeatable script should check for it and ensure the expected trust policy and permissions are attached.

### Section 7: Create the CloudWatch log group

```bash
aws logs create-log-group --log-group-name /ecs/beans-api --region $AWS_REGION
```

CloudWatch is AWS's monitoring and logging service. This command creates a log group named `/ecs/beans-api`.

The ECS task definition must also configure the `awslogs` log driver to use this exact log group and region. Creating the log group alone does not automatically send application logs there.

The command fails if the log group already exists. A reusable script should check first or handle the already-exists error.

### Section 8: Render and register the ECS Task Definition

#### Render the template

```bash
sed -e "s/\${AWS_ACCOUNT_ID}/$AWS_ACCOUNT_ID/g" \
    -e "s/\${AWS_REGION}/$AWS_REGION/g" \
    task-definition.json > task-definition-rendered.json
```

`sed` is a stream editor commonly used to search and replace text.

The command reads `task-definition.json` and replaces:

- `${AWS_ACCOUNT_ID}` with the actual AWS account ID.
- `${AWS_REGION}` with the selected AWS region.

The `g` flag means replace all occurrences on each line. `>` redirects the result into a new file named `task-definition-rendered.json`.

For example, the template may contain:

```json
{
  "image": "${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/beans-api:latest"
}
```

After rendering, it will contain the actual account ID and region in the image URI.

#### Register the task definition

```bash
aws ecs register-task-definition \
  --cli-input-json file://task-definition-rendered.json \
  --region $AWS_REGION
```

This registers the rendered JSON with ECS. `file://` tells the AWS CLI to read the JSON from a local file.

A Task Definition describes how ECS should run a task. It commonly specifies:

| Configuration | Meaning |
|---|---|
| Image | Which Docker image to run. |
| CPU | CPU units allocated to the task. |
| Memory | Memory allocated to the task. |
| Port mapping | Container port and, where applicable, transport protocol. |
| Execution role | Permissions for image pulling and log delivery. |
| Task role | Permissions available to application code, if required. |
| Environment variables | Application configuration. |
| Log configuration | Where container logs should be sent. |

Task Definition revisions are created over time. For example:

```text
beans-api:1
beans-api:2
beans-api:3
```

Each new registration for the same family creates another revision. For deterministic deployments, capture and use the exact revision ARN returned by `register-task-definition`, rather than relying on a family name that resolves to the latest active revision.

### Section 9: Find the default VPC and subnet

#### Find the default VPC

```bash
VPC_ID=$(aws ec2 describe-vpcs --filters "Name=isDefault,Values=true" \
  --query "Vpcs[0].VpcId" --output text)
```

A VPC (Virtual Private Cloud) is an isolated virtual network in AWS. This command filters for the default VPC and extracts the first matching VPC ID.

The original command does not explicitly pass `--region`; AWS CLI configuration/default region therefore determines which region is queried. For consistency, include `--region "$AWS_REGION"`.

#### Find a default subnet in that VPC

```bash
SUBNET_ID=$(aws ec2 describe-subnets \
  --filters "Name=vpc-id,Values=$VPC_ID" "Name=default-for-az,Values=true" \
  --query "Subnets[0].SubnetId" --output text)
```

A subnet is an IP address range inside a VPC. This command filters subnets to those belonging to the selected VPC and marked as default for an Availability Zone, then selects the first result.

Conceptually:

```text
VPC
 |
 +-- Subnet A (Availability Zone 1)
 |
 +-- Subnet B (Availability Zone 2)
 |
 +-- Subnet C (Availability Zone 3)
```

The original script selects only one subnet. Production services commonly use subnets in at least two Availability Zones to improve availability. The subnet must also have suitable routing for the chosen public/private networking design.

### Section 10: Find or create the Security Group

First, the script searches for an existing security group:

```bash
SG_ID=$(aws ec2 describe-security-groups \
  --filters "Name=group-name,Values=beans-api-sg" "Name=vpc-id,Values=$VPC_ID" \
  --query "SecurityGroups[0].GroupId" --output text)
```

A Security Group is a virtual firewall associated with network interfaces. The query looks for a group named `beans-api-sg` in the selected VPC and extracts its ID.

Then:

```bash
if [ "$SG_ID" = "None" ]; then
```

This is a Bash conditional. If AWS CLI returns the text `None`, the script assumes no matching group was found and executes the commands inside the `if` block.

Create the group:

```bash
SG_ID=$(aws ec2 create-security-group \
  --group-name beans-api-sg \
  --description "Security group for Beans API ECS service" \
  --vpc-id $VPC_ID \
  --query GroupId --output text)
```

This creates the security group in the selected VPC and stores the returned group ID in `SG_ID`.

Add an inbound rule:

```bash
aws ec2 authorize-security-group-ingress \
  --group-id $SG_ID --protocol tcp --port 8000 --cidr 0.0.0.0/0
```

| Parameter | Meaning |
|---|---|
| `--group-id` | Security Group to modify. |
| `--protocol tcp` | Allow TCP traffic. |
| `--port 8000` | Allow traffic to port 8000. |
| `--cidr 0.0.0.0/0` | Allow traffic from all IPv4 addresses. |

Port 8000 is used because the FastAPI application is expected to listen on that port.

**Security warning:** `0.0.0.0/0` exposes this inbound port to all IPv4 sources. For production, it is generally better to put an Application Load Balancer (ALB) in front of the service and allow task ingress only from the ALB's Security Group. Also note that the original script adds the inbound rule only when it creates the group; if the group already exists, it does not verify that the required rule is present.

Finally:

```bash
echo "Using SG: $SG_ID  Subnet: $SUBNET_ID"
```

Prints the selected Security Group and subnet IDs for visibility while running the deployment.

### Section 11: Create or update the ECS Service

First, inspect the service status:

```bash
SERVICE_STATUS=$(aws ecs describe-services \
  --cluster $CLUSTER --services $SERVICE \
  --query "services[0].status" --output text --region $AWS_REGION)
```

This asks ECS to describe the service and extracts its status. An existing service normally reports `ACTIVE`; if it does not exist, the query commonly returns `None`.

The conditional:

```bash
if [ "$SERVICE_STATUS" = "ACTIVE" ]; then
```

checks whether the service is already active.

#### If the service exists: update it

```bash
aws ecs update-service \
  --cluster $CLUSTER --service $SERVICE \
  --task-definition beans-api --region $AWS_REGION
```

This updates the existing ECS service to use the `beans-api` task definition family. Using only the family name resolves to the latest active revision. For a deterministic release, use the exact revision ARN returned by the registration command.

#### If the service does not exist: create it

```bash
aws ecs create-service \
  --cluster $CLUSTER \
  --service-name $SERVICE \
  --task-definition beans-api \
  --desired-count 1 \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[$SUBNET_ID],securityGroups=[$SG_ID],assignPublicIp=ENABLED}" \
  --region $AWS_REGION
```

| Parameter | Meaning |
|---|---|
| `--cluster` | ECS cluster in which to create the service. |
| `--service-name` | Name of the ECS service. |
| `--task-definition` | Task Definition family/revision to run. |
| `--desired-count 1` | Initially request one running task. |
| `--launch-type FARGATE` | Use AWS Fargate compute. |
| `--network-configuration` | Configure the task's VPC networking. |
| `subnets` | Subnet(s) in which tasks can be placed. |
| `securityGroups` | Security Group(s) attached to task network interfaces. |
| `assignPublicIp=ENABLED` | Request a public IP for the task. |

With Fargate and `awsvpc` networking, each task gets its own Elastic Network Interface (ENI). Fargate means AWS manages the underlying server infrastructure; you specify the task's CPU, memory, image and networking instead of managing EC2 hosts.

Enabling a public IP does not by itself guarantee internet reachability. The subnet's route table must have an appropriate route to an Internet Gateway, and the Security Group and network ACLs must permit the traffic.

### Section 12: Register the ECS service as a scalable target

```bash
aws application-autoscaling register-scalable-target \
  --service-namespace ecs \
  --resource-id service/$CLUSTER/$SERVICE \
  --scalable-dimension ecs:service:DesiredCount \
  --min-capacity 1 --max-capacity 4 --region $AWS_REGION
```

This tells AWS Application Auto Scaling that it is allowed to change the desired task count of this ECS service.

- `--service-namespace ecs`: The scalable service namespace is ECS.
- `--resource-id service/$CLUSTER/$SERVICE`: Identifies the ECS service.
- `--scalable-dimension ecs:service:DesiredCount`: The value that can be adjusted is the service's desired task count.
- `--min-capacity 1`: Do not scale below one desired task.
- `--max-capacity 4`: Do not scale above four desired tasks.

Conceptually:

```text
Minimum Tasks = 1
Maximum Tasks = 4

       ECS Service
            |
      Auto Scaling
            |
       Desired Count
        1 to 4 tasks
```

### Section 13: Create the scale-out policy

```bash
SCALE_OUT_ARN=$(aws application-autoscaling put-scaling-policy \
  --policy-name beans-api-scale-out --service-namespace ecs \
  --resource-id service/$CLUSTER/$SERVICE \
  --scalable-dimension ecs:service:DesiredCount \
  --policy-type StepScaling \
  --step-scaling-policy-configuration '{"AdjustmentType":"ChangeInCapacity","StepAdjustments":[{"MetricIntervalLowerBound":0,"ScalingAdjustment":1}],"Cooldown":60}' \
  --query PolicyARN --output text --region $AWS_REGION)
```

This creates a Step Scaling policy that adds one task when its CloudWatch alarm enters the `ALARM` state and the breach falls in the configured metric interval.

The policy JSON:

```json
{
  "AdjustmentType": "ChangeInCapacity",
  "StepAdjustments": [
    {
      "MetricIntervalLowerBound": 0,
      "ScalingAdjustment": 1
    }
  ],
  "Cooldown": 60
}
```

- `AdjustmentType: ChangeInCapacity`: Adjust the desired count by an absolute number.
- `MetricIntervalLowerBound: 0`: This step applies to a non-negative breach interval relative to the alarm threshold.
- `ScalingAdjustment: 1`: Add one to the desired task count.
- `Cooldown: 60`: Use a 60-second cooldown for this scaling policy.

The `--query PolicyARN --output text` extracts the policy ARN from the AWS response and saves it in `SCALE_OUT_ARN`. The CloudWatch high-CPU alarm uses this ARN as its alarm action.

Example intended behavior:

```text
Current desired tasks = 1
          |
Average CPU > 70%
          |
High-CPU CloudWatch alarm enters ALARM
          |
Scale-out policy is invoked
          |
Desired count increases by 1
          |
ECS attempts to start another task
```

### Section 14: Create the scale-in policy

```bash
SCALE_IN_ARN=$(aws application-autoscaling put-scaling-policy \
  --policy-name beans-api-scale-in --service-namespace ecs \
  --resource-id service/$CLUSTER/$SERVICE \
  --scalable-dimension ecs:service:DesiredCount \
  --policy-type StepScaling \
  --step-scaling-policy-configuration '{"AdjustmentType":"ChangeInCapacity","StepAdjustments":[{"MetricIntervalUpperBound":0,"ScalingAdjustment":-1}],"Cooldown":300}' \
  --query PolicyARN --output text --region $AWS_REGION)
```

This creates the opposite policy: reduce the desired task count by one when the low-CPU alarm invokes it.

The JSON:

```json
{
  "AdjustmentType": "ChangeInCapacity",
  "StepAdjustments": [
    {
      "MetricIntervalUpperBound": 0,
      "ScalingAdjustment": -1
    }
  ],
  "Cooldown": 300
}
```

- `AdjustmentType: ChangeInCapacity`: Change the desired count by a fixed amount.
- `MetricIntervalUpperBound: 0`: This step applies to a non-positive breach interval relative to the alarm threshold.
- `ScalingAdjustment: -1`: Decrease the desired task count by one.
- `Cooldown: 300`: Use a 300-second cooldown.

The scalable target's minimum capacity of one prevents the desired count from scaling below one.

Example intended behavior:

```text
Current desired tasks = 3
          |
Average CPU < 10%
          |
Low-CPU CloudWatch alarm enters ALARM
          |
Scale-in policy is invoked
          |
Desired count decreases by 1
          |
ECS attempts to stop one task
```

### Section 15: Create the high-CPU CloudWatch alarm

```bash
aws cloudwatch put-metric-alarm \
  --alarm-name beans-api-cpu-high --metric-name CPUUtilization --namespace AWS/ECS \
  --dimensions Name=ClusterName,Value=$CLUSTER Name=ServiceName,Value=$SERVICE \
  --statistic Average --period 60 --threshold 70 \
  --comparison-operator GreaterThanThreshold --evaluation-periods 1 \
  --alarm-actions $SCALE_OUT_ARN --region $AWS_REGION
```

This creates a CloudWatch alarm that monitors average CPU utilization for the specified ECS cluster and service.

| Parameter | Meaning |
|---|---|
| `--alarm-name beans-api-cpu-high` | Name of the alarm. |
| `--metric-name CPUUtilization` | Metric to monitor. |
| `--namespace AWS/ECS` | ECS CloudWatch metric namespace. |
| `--dimensions` | Identifies the cluster and service whose metric is being monitored. |
| `--statistic Average` | Evaluate the average metric statistic. |
| `--period 60` | Use 60-second metric periods. |
| `--threshold 70` | Threshold is 70 percent. |
| `--comparison-operator GreaterThanThreshold` | Breach occurs when CPU is greater than 70. |
| `--evaluation-periods 1` | One breaching period is enough for the configured evaluation. |
| `--alarm-actions` | Invoke the scale-out policy when the alarm enters `ALARM`. |

Flow:

```text
CPU utilization > 70%
          |
          v
CloudWatch high-CPU alarm
          |
          v
Scale-out policy
          |
          v
Desired count + 1
          |
          v
ECS attempts to start another task
```

### Section 16: Create the low-CPU CloudWatch alarm

```bash
aws cloudwatch put-metric-alarm \
  --alarm-name beans-api-cpu-low --metric-name CPUUtilization --namespace AWS/ECS \
  --dimensions Name=ClusterName,Value=$CLUSTER Name=ServiceName,Value=$SERVICE \
  --statistic Average --period 60 --threshold 10 \
  --comparison-operator LessThanThreshold --evaluation-periods 5 \
  --alarm-actions $SCALE_IN_ARN --region $AWS_REGION
```

This creates the low-CPU alarm.

- It monitors average CPU utilization for the ECS service.
- `--threshold 10` sets the threshold to 10 percent.
- `--comparison-operator LessThanThreshold` means the condition is CPU below 10 percent.
- `--period 60` uses 60-second periods.
- `--evaluation-periods 5` requires five evaluation periods to breach before the alarm enters `ALARM`.
- `--alarm-actions $SCALE_IN_ARN` invokes the scale-in policy.

With 60-second periods and five evaluation periods, this generally requires approximately five minutes of low-CPU data before the alarm triggers, assuming the metric is available for each period.

Flow:

```text
CPU utilization < 10%
          |
          v
CloudWatch low-CPU alarm
          |
          v
Scale-in policy
          |
          v
Desired count - 1
          |
          v
ECS attempts to stop one task
```

### Final echo message

```bash
echo "Deployment complete. Run test.sh to verify the endpoint."
```

`echo` prints a message in the terminal. It does not verify that the ECS task reached `RUNNING`, that the container passed a health check, or that the API endpoint responds successfully. A deployment waiter and an HTTP test are needed for those checks.

---

## 4. Complete annotated `deploy.sh` file

The following is a commented version of the script. Comments are placed above the relevant commands. It also includes two basic safety improvements:

- `set -euo pipefail` stops the script when a command fails, an unset variable is used, or a pipeline fails.
- Credential exports are left commented out so that secrets are not hard-coded in the script.

**Note:** This version is explanatory and safer in a few ways, but it is not yet fully idempotent. Some resource-creation commands can still fail if the resources already exist. It also retains the original one-subnet/public-IP design and CPU Step Scaling approach.

```bash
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


```

---

## 5. Important issues and improvements in the original deployment script

The script is useful for learning and an initial deployment, but consider these points before using it as a production deployment process.

| Issue | What to consider |
|---|---|
| ECR repository | `create-repository` fails if the repository already exists. Check first or handle the already-exists exception. |
| IAM role | `create-role` fails if the role already exists. Check and validate the trust policy and attached permissions. |
| CloudWatch log group | `create-log-group` can fail if the log group already exists. Check first or handle the existing-resource error. |
| Security Group | If the Security Group already exists, the script does not verify that the port 8000 ingress rule exists. |
| Subnet | Only one subnet is selected. Production services commonly use subnets across at least two Availability Zones. |
| Public IP | A public IP alone does not guarantee internet connectivity. The subnet needs the appropriate route to an Internet Gateway, and firewall rules must permit traffic. |
| Auto Scaling | The script uses CPU-based Step Scaling. Target Tracking is another common option and can be simpler to operate for average CPU targets. |
| Health check | The script does not wait for the ECS service to become stable or verify the FastAPI health endpoint. |
| Load Balancer | No Application Load Balancer is configured. For a production public API, an ALB is commonly used for a stable entry point, health checks and routing. |
| Image tag | `latest` is mutable and can make deployments harder to reproduce. Prefer a version or Git commit SHA tag. |
| Task Definition revision | The service update uses the family name `beans-api`, not the exact revision ARN. Capture and deploy the exact registered revision for deterministic releases. |
| Task role | If application code calls AWS APIs, configure a separate least-privilege task role. The execution role is not a substitute. |

### Task Definition compatibility reminder

The task definition should include the correct Fargate compatibility and network mode. For example, its structure should contain settings similar to:

```json
{
  "family": "beans-api",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "executionRoleArn": "arn:aws:iam::YOUR_ACCOUNT_ID:role/ecsTaskExecutionRole"
}
```

It must also define appropriate CPU and memory values, container definitions, the image URI, port mappings and CloudWatch logging. The actual values must match the application and Fargate requirements.

---

## 6. Deployment execution order — quick revision

Remember this sequence when deploying an ML API or another containerized application to ECS:

1. **AWS Authentication** — Verify the AWS identity and region.
2. **ECR Repository** — Prepare image storage.
3. **Docker Build → Tag → Push** — Build the image and upload it to AWS.
4. **ECS Cluster + IAM + CloudWatch** — Prepare the cluster, permissions and log group.
5. **Task Definition** — Register the container configuration.
6. **VPC + Subnet + Security Group** — Prepare task networking and firewall rules.
7. **ECS Service** — Start and maintain the application on Fargate.
8. **Auto Scaling** — Configure scalable capacity, policies and CloudWatch alarms.

The key lifecycle is:

```text
Local source code
      |
      v
Docker build
      |
      v
Docker image
      |
      v
ECR push
      |
      v
ECS Task Definition registration
      |
      v
ECS Service
      |
      v
Fargate task starts
      |
      v
FastAPI container runs
      |
      v
CloudWatch monitors CPU
      |
      v
Application Auto Scaling adjusts desired task count
```

## 7. Running the script on Windows

This is a Bash script, not a PowerShell script. On Windows, run it using **WSL** or **Git Bash**, not by executing it directly as PowerShell syntax.

Before running it, make sure:

- AWS CLI is installed and authenticated.
- Docker Desktop is running.
- The current directory contains the Dockerfile and `task-definition.json`.
- The task definition has the correct image placeholders, execution role, CPU/memory, port mapping and log configuration.
- The AWS identity has the necessary permissions to create and update the required ECR, ECS, IAM, EC2 networking, CloudWatch and Application Auto Scaling resources.

The deployment script's final `echo` is not a health verification. After deployment, verify that the ECS service has reached a stable state, that a task is `RUNNING`, inspect its logs in CloudWatch, and call the FastAPI health endpoint.

---

**End of document.** This file is intended to be the complete learning reference for the supplied `deploy.sh` script and its AWS ECS/Fargate deployment flow.
