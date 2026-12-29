# AWS deployment

The stack ran on AWS and is now shut down to avoid ongoing cost. The code to rebuild it stays in this repo: Terraform in `rag-core/infra/terraform/` and Kubernetes manifests in `rag-core/deploy/k8s/`. For local testing, see the [Docker Compose guide](LOCAL_DEVELOPMENT.md).

## What the Terraform builds

| Piece | Resource | Role |
|---|---|---|
| Network | VPC with one public and two private subnets | RDS sits in the private subnets |
| Firewall | Security groups | SSH, the K3s API and the Ray dashboard open only to `your_ip_cidr`; the Ray job API open to the Lambda; the API on NodePort 30000 open to the internet |
| App host | One EC2 `t3.micro` with a 2 GiB swap file | On boot installs Docker, K3s and a single-node Ray head (`user-data.sh.tftpl`) |
| API | K3s on the EC2 host | Runs the API, Qdrant, Redis and the sandbox from `rag-core/deploy/k8s/` |
| Database | RDS Postgres `db.t3.micro` | Chat history |
| Documents | S3 bucket, public access blocked | Source files for ingestion |
| Ingestion trigger | Lambda on S3 `ObjectCreated` | Submits a Ray job for each new file through the Ray job API on the EC2 host |
| Images | Two ECR repositories with lifecycle policies | API and sandbox images |
| Access | IAM roles for EC2 and Lambda | S3 read, ECR pull, CloudWatch agent, Lambda VPC access |
| Cost guard | AWS Budgets alert at $1 a month | Emails `alert_email` when spend passes it |

The knowledge graph lived outside AWS on Neo4j AuraDB Free, and the LLM was Groq's API.

## Why it is shut down

Everything above runs around the clock, and once the free tier ends the instance, the database and the rest bill by the hour whether or not anyone uses the app. For a portfolio project with no regular users that cost wasn't worth it, so the resources were destroyed. Keeping the Terraform shows the full deployment without paying for it.

## Rebuilding it

```bash
cd rag-core/infra/terraform
cp terraform.tfvars.example terraform.tfvars   # fill in db_password, alert_email, your_ip_cidr
terraform init && terraform apply
```

Then sync `rag-core/` to `rag_code_root` on the instance with a `.env`, push the API and sandbox images to ECR, and run `make deploy` there. `terraform destroy` removes everything again.
