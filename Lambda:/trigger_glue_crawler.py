"""
=====================================================================
File:        trigger_glue_crawler.py
Purpose:     Automatically start the Glue Crawler whenever a new file
             is uploaded to the S3 'raw/' folder.
Runtime:     Python 3.12
Trigger:     S3 PUT event on bucket prefix raw/
Permissions: Lambda role must allow glue:StartCrawler
=====================================================================
"""

import json
import logging
import boto3
from botocore.exceptions import ClientError

# Configure logging — this goes to CloudWatch Logs automatically
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize the Glue client (boto3 is the AWS SDK for Python)
glue_client = boto3.client("glue")

# Name of the crawler we want to trigger — must match what's in AWS Glue
CRAWLER_NAME = "sales-data-crawler"


def lambda_handler(event, context):
    """
    Entry point for AWS Lambda. AWS passes in 'event' (info about what
    triggered us) and 'context' (info about the runtime environment).
    """
    logger.info("Lambda triggered. Event: %s", json.dumps(event))

    try:
        # Loop through every record in the event — usually one,
        # but S3 can batch multiple uploads into a single invocation.
        for record in event.get("Records", []):
            bucket = record["s3"]["bucket"]["name"]
            key = record["s3"]["object"]["key"]
            logger.info("New object detected: s3://%s/%s", bucket, key)

        # Start the Glue Crawler
        response = glue_client.start_crawler(Name=CRAWLER_NAME)
        logger.info("Successfully started Glue crawler '%s'.", CRAWLER_NAME)

        return {
            "statusCode": 200,
            "body": json.dumps(
                {
                    "message": f"Crawler '{CRAWLER_NAME}' started.",
                    "response": str(response),
                }
            ),
        }

    except ClientError as error:
        # Common case: the crawler is already running — that's fine, log it.
        error_code = error.response["Error"]["Code"]
        if error_code == "CrawlerRunningException":
            logger.warning("Crawler already running. Skipping this trigger.")
            return {
                "statusCode": 200,
                "body": json.dumps(
                    {"message": "Crawler is already running; no action taken."}
                ),
            }

        # Anything else is a real error — log it and re-raise so AWS records the failure
        logger.error("Failed to start crawler: %s", error)
        raise