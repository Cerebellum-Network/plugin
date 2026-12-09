---
name: storage
description: Store and read files in Cere storage through its S3-compatible API (ddc-s3-gateway) with the AWS CLI, boto3 or any S3 client - buckets, objects, public and private reads, presigned URLs - and move an agent's inputs and outputs between storage and a Cere sandbox without putting S3 secrets in the sandbox. Use when someone wants to save an agent's results, keep files, share an output by link, or read inputs from Cere storage or "DDC storage".
---

# Cere storage (S3-compatible)

**Prefer retrieval.** https://docs.compute.dev.ddcdragon.com/storage/quickstart.md, `/storage/s3-credentials.md`,
`/storage/s3-api.md` (supported operations and limits), `/storage/public-and-private.md`.

## Connect

| Setting | Value |
|---|---|
| endpoint | `https://ddc-s3-gateway.compute.dev.ddcdragon.com` |
| region | `eu-central-1` |
| addressing | path style |
| checksums | `request_checksum_calculation = when_required`, `response_checksum_validation = when_required` (or the env vars `AWS_REQUEST_CHECKSUM_CALCULATION=when_required`, `AWS_RESPONSE_CHECKSUM_VALIDATION=when_required`) |

The credential (access key ID + secret) is created by a person in the Developer Console → Access tokens → **Create
S3 credential**; their wallet signs it. You cannot create one from code. Ask the user to put it in an AWS profile
(`[profile cere]` in `~/.aws/config` with the settings above, keys in `~/.aws/credentials`) or in
`AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` in their shell. Never ask them to paste the secret into the chat.

- A credential reads and writes for **24 hours** after it was created; then reads and writes fail with
  `AccessDenied ... failed to mint DDC token` and the user creates a new one. Listing still works.
- `aws --profile cere s3 ls`, `aws --profile cere s3 cp out/report.md s3://<bucket>/reports/`;
  `boto3.Session(profile_name="cere").client("s3")`.
- For `cere agent push/pull` (agent definitions in the bucket), the CLI needs it too:
  `cere login --s3-access-key-id <id> --s3-bucket <name> --s3-secret-stdin`.

## Storage and sandboxes

S3 requests are signed with the secret (SigV4), so the egress proxy cannot add the credential the way it adds a
header. Keep the secret on the developer's machine:

1. **Driver moves the files** (simplest). The driver downloads inputs with boto3 and `sb.write_file`s them, and
   uploads what the agent wrote (`sb.read_file`) after the run.
2. **Presigned URLs.** The driver signs one URL per object (`s3.generate_presigned_url("get_object" | "put_object",
   ..., ExpiresIn=3600)`), passes them in the input, and allows the sandbox
   `ddc-s3-gateway.compute.dev.ddcdragon.com:GET,PUT:/<bucket>/`. The sandbox uses plain HTTP GET/PUT; the URL
   expires.
3. Never put the S3 secret in the sandbox's env or files.

Share a result: a presigned GET URL (expires), or make one object public (see `/storage/public-and-private.md`).
