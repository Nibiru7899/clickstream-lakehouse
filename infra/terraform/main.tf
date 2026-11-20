terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region  = var.region
  profile = var.profile
}

variable "region" {
  type    = string
  default = "ap-south-1"
}

variable "profile" {
  type    = string
  default = "capstone"
}

variable "bucket_name" {
  type        = string
  description = "Globally unique bucket for Gold data and Athena results."
}

variable "alert_email" {
  type        = string
  description = "Receives the $5 budget alert."
}

# ---- S3: private, encrypted, no versioning on the data bucket ----
resource "aws_s3_bucket" "lake" {
  bucket        = var.bucket_name
  force_destroy = true # `make aws-down` must be able to empty and delete it
}

resource "aws_s3_bucket_public_access_block" "lake" {
  bucket                  = aws_s3_bucket.lake.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id
  rule {
    id     = "expire-athena-results"
    status = "Enabled"
    filter {
      prefix = "athena-results/"
    }
    expiration {
      days = 1
    }
  }
}

# ---- Glue: schema declared here, no crawlers ----
resource "aws_glue_catalog_database" "gold" {
  name = "clickstream_gold"
}

locals {
  gold_location = "s3://${aws_s3_bucket.lake.bucket}/gold"

  # Date-grained marts: Hive-partitioned by event_date with partition projection.
  partitioned = {
    fct_funnel_daily = [
      ["view_events", "bigint"], ["cart_events", "bigint"], ["purchase_events", "bigint"],
      ["active_users", "bigint"], ["active_sessions", "bigint"], ["purchasing_users", "bigint"],
      ["revenue", "decimal(18,2)"], ["bot_events", "bigint"],
    ]
    fct_cart_abandonment = [
      ["cat_l1", "string"], ["cat_l2", "string"], ["cat_l3", "string"],
      ["carted_pairs", "bigint"], ["abandoned_pairs", "bigint"],
      ["abandonment_rate", "double"], ["abandoned_value", "decimal(18,2)"],
    ]
  }

  unpartitioned = {
    fct_cohort_retention_weekly = [
      ["cohort_week", "date"], ["weeks_since", "int"], ["cohort_size", "bigint"],
      ["active_users", "bigint"], ["retention_rate", "double"],
    ]
  }
}

resource "aws_glue_catalog_table" "partitioned" {
  for_each      = local.partitioned
  name          = each.key
  database_name = aws_glue_catalog_database.gold.name
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    "classification"                      = "parquet"
    "projection.enabled"                  = "true"
    "projection.event_date.type"          = "date"
    "projection.event_date.range"         = "2019-10-01,2019-12-31"
    "projection.event_date.format"        = "yyyy-MM-dd"
    "projection.event_date.interval"      = "1"
    "projection.event_date.interval.unit" = "DAYS"
    "storage.location.template"           = "${local.gold_location}/${each.key}/event_date=$${event_date}"
  }

  partition_keys {
    name = "event_date"
    type = "date"
  }

  storage_descriptor {
    location      = "${local.gold_location}/${each.key}/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"
    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
    }
    dynamic "columns" {
      for_each = each.value
      content {
        name = columns.value[0]
        type = columns.value[1]
      }
    }
  }
}

resource "aws_glue_catalog_table" "unpartitioned" {
  for_each      = local.unpartitioned
  name          = each.key
  database_name = aws_glue_catalog_database.gold.name
  table_type    = "EXTERNAL_TABLE"
  parameters    = { "classification" = "parquet" }

  storage_descriptor {
    location      = "${local.gold_location}/${each.key}/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"
    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
    }
    dynamic "columns" {
      for_each = each.value
      content {
        name = columns.value[0]
        type = columns.value[1]
      }
    }
  }
}

# ---- Athena: hard 1 GB scan cap per query, results expire after 1 day ----
resource "aws_athena_workgroup" "bench" {
  name          = "clickstream-bench"
  force_destroy = true
  configuration {
    enforce_workgroup_configuration    = true
    bytes_scanned_cutoff_per_query     = 1073741824
    publish_cloudwatch_metrics_enabled = false
    result_configuration {
      output_location = "s3://${aws_s3_bucket.lake.bucket}/athena-results/"
      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
}

# ---- Budget: $5 alarm ----
resource "aws_budgets_budget" "cap" {
  name         = "clickstream-5usd"
  budget_type  = "COST"
  limit_amount = "5"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.alert_email]
  }
}

output "bucket" {
  value = aws_s3_bucket.lake.bucket
}

output "workgroup" {
  value = aws_athena_workgroup.bench.name
}
