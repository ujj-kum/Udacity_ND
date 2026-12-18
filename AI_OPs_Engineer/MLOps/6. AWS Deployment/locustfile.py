from locust import HttpUser, task, between

class BeansUser(HttpUser):
    wait_time = between(0.1, 0.5)

    @task
    def predict(self):
        with open("test-image.jpg", "rb") as f:
            self.client.post(
                "/predict",
                files={"file": ("test-image.jpg", f, "image/jpeg")},
            )

# locust --host http://3.239.57.255:8000 --users 100 --spawn-rate 10 --headless -t 2m

# Fetch the public IP via CLI (Git Bash safe)
# export MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL="*"
# REGION="us-east-1"
# CLUSTER="beans-api-cluster"
# SERVICE="beans-api-service"

# TASK_ARN=$(aws ecs list-tasks \
#   --cluster "$CLUSTER" --service-name "$SERVICE" \
#   --desired-status RUNNING --region "$REGION" \
#   --query 'taskArns[0]' --output text)

# ENI_ID=$(aws ecs describe-tasks \
#   --cluster "$CLUSTER" --tasks "$TASK_ARN" --region "$REGION" \
#   --query 'tasks[0].attachments[0].details[?name==`networkInterfaceId`].value' \
#   --output text)

# aws ec2 describe-network-interfaces \
#   --network-interface-ids "$ENI_ID" --region "$REGION" \
#   --query 'NetworkInterfaces[0].Association.PublicIp' --output text
