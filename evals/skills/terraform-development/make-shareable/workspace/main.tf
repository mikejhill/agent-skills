provider "aws" {
  region = "us-east-1"
}

resource "aws_sqs_queue" "dlq_queue" {
  name = "orders-dlq"
}

resource "aws_sqs_queue" "main_queue" {
  name                       = "orders"
  visibility_timeout_seconds = 60
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dlq_queue.arn
    maxReceiveCount     = 5
  })

  depends_on = [aws_sqs_queue.dlq_queue]
}

output "queue_url" {
  value = aws_sqs_queue.main_queue.url
}
