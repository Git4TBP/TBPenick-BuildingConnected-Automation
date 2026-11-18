# TB Penick BuildingConnected Automation

Operational automation for TB Penick's Autodesk BuildingConnected estimating workflows.

## Purpose

This application provides operational integration between Autodesk BuildingConnected and TB Penick estimating systems.

The initial workflow automates retrieval and storage of subcontractor bid attachments from BuildingConnected into TB Penick's existing Estimating file structure.

The application is designed to eventually support additional estimating automation, including Azure Communication Services bid communications, without mixing those operational workflows into the BidIQ agent application.

---

## Application Boundary

This application is intentionally separate from the `TBPenick-BuildingConnected-Agent` application.

### TBPenick-BuildingConnected-Agent

The BuildingConnected Agent provides BuildingConnected data and functionality for BidIQ and other AI-assisted workflows.

The Agent owns Autodesk OAuth authorization and token refresh.

### TBPenick-BuildingConnected-Automation

This application performs unattended operational workflows involving BuildingConnected and TB Penick estimating systems.

Responsibilities include:

- Reading BuildingConnected project, bid, invite, package, and attachment data.
- Downloading submitted bid attachments.
- Mapping BuildingConnected projects to approved TB Penick Estimating folders.
- Sanitizing BuildingConnected-derived filenames for Windows.
- Preserving submitted bid revisions.
- Preventing writes to unapproved Estimating locations.
- Sending approved bid files to Power Automate for storage through the On-Premises Data Gateway.
- Supporting estimating communication automation as the application expands.

Agent functionality should not be added to this repository.

---

## Architecture

```text
Autodesk BuildingConnected
          |
          | OAuth / API
          |
          v
TBPenick-BuildingConnected-Agent
          |
          | Owns token refresh
          v
Azure Key Vault
kv-tbp-bc-dev
bc-token-state
          |
          | Read only
          v
func-tbp-buildingconnected-automation
          |
          | Future file handoff
          v
Power Automate
          |
          v
On-Premises Data Gateway
          |
          v
SDGFILE01
          |
          v
TB Penick Estimating SMB Share
```

The automation application does not own Autodesk OAuth authorization or refresh-token rotation.

---

## Azure Resources

Primary workload resources:

```text
Resource Group
rg-tbp-buildingconnected-automation

Function App
func-tbp-buildingconnected-automation

Storage Account
sttbpbcautomation

Application Insights
appi-tbp-buildingconnected-automation
```

The Function App runs on Azure Functions Flex Consumption using Linux and Python 3.13.

### Runtime Identity

`func-tbp-buildingconnected-automation` uses a system-assigned managed identity.

The managed identity is used for Azure resource authentication wherever supported.

For BuildingConnected authentication, the Function App has read-only access to the existing BuildingConnected token state in:

```text
Key Vault:
kv-tbp-bc-dev

Secret:
bc-token-state
```

The automation Function App has the `Key Vault Secrets User` role.

It does not have permission to rotate or modify the BuildingConnected token state.

---

## BuildingConnected Authentication Ownership

BuildingConnected OAuth ownership is deliberately separated.

```text
func-tbp-buildingconnected-dev
          |
          | Authorization Code flow
          | Refresh-token rotation
          v
      bc-token-state
          |
          | Read only
          v
func-tbp-buildingconnected-automation
```

The existing BuildingConnected Agent remains the single writer for Autodesk token state.

The automation application:

- Does not store the Autodesk client secret.
- Does not implement an OAuth callback.
- Does not refresh Autodesk tokens.
- Does not modify `bc-token-state`.
- Reads the current access token from Key Vault.
- Uses the access token for BuildingConnected API requests.

This prevents multiple applications from competing to rotate Autodesk refresh tokens.

---

## GitHub Repository

Repository:

```text
Git4TBP/TBPenick-BuildingConnected-Automation
```

This repository is separate from:

```text
Git4TBP/TBPenick-BuildingConnected-Agent
```

The separation is intentional so operational automation can be developed, deployed, monitored, and maintained independently from BidIQ.

---

## Continuous Deployment

Changes pushed to the `main` branch deploy automatically using GitHub Actions.

Workflow:

```text
.github/workflows/
main_func-tbp-buildingconnected-automation.yml
```

Deployment uses:

```text
GitHub Actions
      |
      | OpenID Connect
      v
Microsoft Entra ID
      |
      v
Azure Functions
```

No Azure publish profile or long-lived deployment credential is stored in GitHub.

Python dependencies are installed using Azure Functions remote build so packages are built against the Azure Linux runtime.

---

## Source Structure

```text
BuildingConnectedAutomation/
|
|-- function_app.py
|-- host.json
|-- requirements.txt
|-- requirements-dev.txt
|-- README.md
|
|-- buildingconnected/
|   |-- __init__.py
|   |-- auth.py
|   `-- client.py
|
|-- bid_sync/
|   |-- __init__.py
|   |-- mappings.py
|   |-- paths.py
|   `-- service.py
|
|-- tests/
|   |-- test_mappings.py
|   |-- test_paths.py
|   `-- test_bid_service.py
|
`-- .github/
    `-- workflows/
        `-- main_func-tbp-buildingconnected-automation.yml
```

### Module Responsibilities

#### `function_app.py`

Azure Functions entry points only.

The file should remain thin and delegate operational logic to application modules.

#### `buildingconnected/auth.py`

Read-only access to the current BuildingConnected token state stored in Azure Key Vault.

#### `buildingconnected/client.py`

BuildingConnected API client responsible for:

- Authenticated GET requests.
- Request timeouts.
- API response validation.
- Bid retrieval.
- Bid package retrieval.
- Invite retrieval.
- Bid attachment metadata retrieval.
- Immediate retrieval of temporary signed attachment URLs.
- Attachment size enforcement.

#### `bid_sync/mappings.py`

Contains explicitly approved mappings between BuildingConnected project IDs and TB Penick Estimating project folders.

The application must not guess project destinations using fuzzy project-name matching.

#### `bid_sync/paths.py`

Responsible for:

- Windows filename and folder sanitization.
- Construction of approved relative Estimating paths.
- Enforcement of the automation-owned directory structure.

#### `bid_sync/service.py`

Coordinates BuildingConnected bid and attachment validation.

Responsibilities include:

- Verifying a bid belongs to the requested project.
- Verifying an attachment belongs to the requested bid.
- Resolving the bid package.
- Resolving the bidder company.
- Downloading and validating the attachment.
- Producing the approved K Drive destination.

---

## File System Safety Boundary

The application must never accept an arbitrary UNC destination from an API caller.

The SMB root is controlled by the downstream Power Automate/File System integration.

TB Penick Estimating root:

```text
\\sdgfile01\departments\Division1\ESTIMATING
```

Automated BuildingConnected bid downloads may write only beneath:

```text
<Year>\
<Project Folder>\
Bidding Efforts\
Bids Received\
BUILDING CONNECTED\
AUTOMATED BID DOWNLOADS\
```

Existing manually maintained BuildingConnected content must not be:

- Modified.
- Renamed.
- Moved.
- Replaced.
- Deleted.

The `AUTOMATED BID DOWNLOADS` directory establishes the ownership boundary between existing manual processes and this automation.

---

## Project Mapping

BuildingConnected project names do not reliably match TB Penick K Drive project names.

For that reason, project destinations use explicit mappings based on BuildingConnected project ID.

### Current Mapping

BuildingConnected project:

```text
Project ID:
6a82348d6e90079b0a6f085e

BuildingConnected Name:
Seabreeze Block 1 Hotel - San Marcos, CA
```

Approved TB Penick destination:

```text
Year:
2026

Project Folder:
Block 1 Hotel - San Marcos, CA
```

Result:

```text
6a82348d6e90079b0a6f085e
        |
        v
2026\
Block 1 Hotel - San Marcos, CA
```

Unknown BuildingConnected projects are rejected rather than automatically matched.

---

## Year Handling

The Estimating share contains project-year folders going back to 2002.

Historical years are outside the scope of this automation.

Current allowed years:

```text
2026
2027
```

A project's year is part of its explicit project mapping.

Existing projects do not automatically move when the calendar year changes.

For example, a 2026 project that continues receiving bids during 2027 remains mapped to:

```text
ESTIMATING\2026\<Project>
```

New 2027 projects may be mapped to:

```text
ESTIMATING\2027\<Project>
```

---

## Attachment Destination Structure

Approved automated destination structure:

```text
AUTOMATED BID DOWNLOADS
|
|-- <Bid Package>
    |
    `-- <Bidder Company>
        |
        `-- <Attachment>
```

Example:

```text
2026\
Block 1 Hotel - San Marcos, CA\
Bidding Efforts\
Bids Received\
BUILDING CONNECTED\
AUTOMATED BID DOWNLOADS\
Electrical\
White Horse Electric Inc\
WHEI_NC Block 1 - BLDG 3 Hotel_Proposal-Rev1.pdf
```

---

## Revision Handling

BuildingConnected bid revisions should be retained.

The automation does not intentionally replace an earlier submitted bid revision with a newer revision.

BuildingConnected's numeric `revision` field is treated as the authoritative revision number where available.

Idempotency will use BuildingConnected identifiers such as:

```text
Project ID
Bid ID
Attachment ID
Revision
```

to prevent repeated synchronization runs from creating duplicate files.

---

## Filename Sanitization

BuildingConnected attachment names may contain characters that are invalid in Windows filenames.

The application sanitizes:

```text
< > : " / \ | ? *
```

and Windows control characters before creating the destination path.

Example:

```text
Original:
WHEI:NC Block 1 - BLDG 3 Hotel:Proposal-Rev1.pdf

Windows-safe:
WHEI_NC Block 1 - BLDG 3 Hotel_Proposal-Rev1.pdf
```

The original filename is retained in metadata.

---

## Attachment Size Limit

The current Power Automate File System connector design supports a maximum `Create file` size of 20 MB.

The BuildingConnected client therefore enforces:

```text
Maximum supported attachment:
20 MB
```

The size check is enforced against both:

- The declared HTTP `Content-Length`, when available.
- The actual streamed number of downloaded bytes.

Attachments larger than the configured limit must not be submitted to the Power Automate file-write workflow.

Initial testing of ten real BuildingConnected subcontractor bid attachments showed sizes from approximately:

```text
32 KB
to
5 MB
```

The tested White Horse Electric proposal is approximately:

```text
0.46 MB
```

Files larger than the supported threshold will eventually be logged and handled through an exception workflow rather than silently discarded.

---

## Temporary Attachment URLs

BuildingConnected returns short-lived AWS S3 signed URLs for bid attachments.

Observed signed URLs expire after approximately:

```text
60 seconds
```

The application therefore:

1. Requests attachment metadata from BuildingConnected.
2. Receives the temporary signed URL.
3. Immediately downloads the attachment.
4. Discards the signed URL.

Signed URLs must never be:

- Stored long term.
- Written to logs.
- Returned by application APIs.
- Sent to Power 

The downstream integration receives the validated file itself rather than the BuildingConnected signed URL.

---

## HTTP Endpoints

All HTTP routes use Azure Functions `FUNCTION` authorization unless explicitly documented otherwise.

### Health

```text
GET /api/health
```

Purpose:

Validate that the Azure Functions application is operational.

Example response:

```json
{
  "status": "healthy",
  "application": "TBP BuildingConnected Automation"
}
```

---

### BuildingConnected Status

```text
GET /api/buildingconnected/status
```

Purpose:

Validate:

- Key Vault authentication.
- Access to `bc-token-state`.
- BuildingConnected API authentication.
- BuildingConnected API connectivity.

Example:

```json
{
  "status": "connected",
  "keyVault": "accessible",
  "buildingConnected": "reachable"
}
```

Token values and Key Vault contents are never returned.

---

### Bid Attachment Preview

```text
POST /api/projects/{projectId}/bids/{bidId}/attachments/{attachmentId}/preview
```

Purpose:

Retrieve and validate one real BuildingConnected bid attachment without performing a file-system write.

The endpoint:

1. Validates the project mapping.
2. Retrieves the submitted bid.
3. Verifies project ownership.
4. Verifies attachment ownership.
5. Retrieves the bid package.
6. Retrieves the bidder company.
7. Retrieves a fresh signed attachment URL.
8. Downloads the attachment.
9. Enforces the attachment size threshold.
10. Sanitizes the filename.
11. Calculates the approved K Drive destination.
12. Returns safe metadata.

The endpoint does not write the file to Power Automate or the K Drive.

Example result from the White Horse Electric test:

```json
{
  "projectId": "6a82348d6e90079b0a6f085e",
  "bidId": "6ae9d550f149b7a78d3896d9",
  "attachmentId": "6ae9d558401704546a2c7a3d",
  "revision": 1,
  "bidPackage": "Electrical",
  "bidderCompany": "White Horse Electric Inc",
  "originalFileName": "WHEI:NC Block 1 - BLDG 3 Hotel:Proposal-Rev1.pdf",
  "relativeDestination": "2026\\Block 1 Hotel - San Marcos, CA\\Bidding Efforts\\Bids Received\\BUILDING CONNECTED\\AUTOMATED BID DOWNLOADS\\Electrical\\White Horse Electric Inc\\WHEI_NC Block 1 - BLDG 3 Hotel_Proposal-Rev1.pdf",
  "sizeBytes": 478686,
  "sizeMb": 0.46,
  "readyForPowerAutomate": true
}
```

---

## Local Development

### Requirements

- Python 3.14 for the current local development environment.
- Azure Functions Core Tools 4.
- Azure CLI.
- Git.
- Access to the TB Penick Azure tenant for BuildingConnected API integration testing.

Azure currently runs the Function App on Python 3.13.

### Create Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Verify:

```powershell
where.exe python
```

The first result should be:

```text
BuildingConnectedAutomation\.venv\Scripts\python.exe
```

### Install Development Dependencies

```powershell
python -m pip install -r requirements-dev.txt
```

`requirements-dev.txt` includes:

```text
-r requirements.txt
pytest
```

Production dependencies remain in `requirements.txt`.

---

## Local Settings

Local development configuration belongs in:

```text
local.settings.json
```

This file must not be committed.

Required non-secret BuildingConnected settings:

```text
BC_BASE_URL
BC_KEY_VAULT_URL
BC_TOKEN_SECRET_NAME
```

Current configuration:

```text
BC_BASE_URL=
https://developer.api.autodesk.com/construction/buildingconnected/v2

BC_KEY_VAULT_URL=
https://kv-tbp-bc-dev.vault.azure.net/

BC_TOKEN_SECRET_NAME=
bc-token-state
```

Local Azure authentication uses `DefaultAzureCredential`.

When the developer is authenticated with Azure CLI, `DefaultAzureCredential` can use `AzureCliCredential` to access permitted Azure resources.

In Azure, the same application code uses the Function App's system-assigned managed identity.

---

## Run Locally

```powershell
func start
```

Expected functions currently include:

```text
health
buildingconnected_status
preview_bid_attachment
```

---

## Testing

Run:

```powershell
python -m pytest -v
```

Current automated tests cover:

- Seabreeze project mapping.
- Unknown project rejection.
- Windows filename sanitization.
- Electrical bid destination generation.
- White Horse attachment preview behavior.
- Rejection of an attachment that does not belong to the requested bid.

All tests should pass before committing or deploying changes.

---

## Security Requirements

- Never store Autodesk client secrets in this repository.
- Never store BuildingConnected access or refresh tokens in source code.
- Never log access tokens.
- Never log refresh tokens.
- Never log signed S3 URLs.
- Never log customer file contents.
- Never commit `local.settings.json`.
- Never commit Function keys.
- Never commit Power Automate callback/trigger secrets.
- Never allow callers to specify arbitrary SMB/UNC destinations.
- Use Managed Identity for Azure resource authentication wherever supported.
- Grant least-privilege Key Vault access.
- Keep Autodesk token refresh ownership in the BuildingConnected Agent.
- Reject unknown project mappings rather than guessing destinations.
- Keep automated writes inside `AUTOMATED BID DOWNLOADS`.

---

## Current Status

Completed:

- Separate GitHub repository.
- Separate Azure Function App.
- Flex Consumption configuration.
- Dedicated Azure storage.
- Dedicated Application Insights.
- System-assigned managed identity.
- GitHub Actions OIDC deployment.
- Azure remote Python build.
- Local and Azure health endpoint validation.
- Read-only Key Vault authentication.
- BuildingConnected API connectivity.
- Explicit Seabreeze project mapping.
- Allowed-year controls.
- Windows filename sanitization.
- Automated destination generation.
- Attachment/bid/project relationship validation.
- Real BuildingConnected attachment retrieval.
- Temporary S3 URL consumption.
- 20 MB file-size enforcement.
- White Horse Electric attachment preview.
- Automated tests for mappings, paths, and bid attachment validation.

Not yet implemented:

- Power Automate HTTP/file handoff.
- Actual SMB/K Drive write.
- Idempotency persistence.
- Duplicate-file handling.
- Full bid synchronization.
- Full bid-package synchronization.
- Full project synchronization.
- Nightly scheduled synchronization.
- Oversized-file exception workflow.
- Operational notifications/alerting.
- ACS estimating email integration.

---

## Next Implementation Milestone

The next milestone crosses the application's first write boundary:

```text
Azure Function
      |
      v
Power Automate
      |
      v
On-Premises Data Gateway
      |
      v
SDGFILE01
      |
      v
AUTOMATED BID DOWNLOADS
```

The first write test should use the already validated White Horse Electric proposal.

Success criteria:

1. BuildingConnected attachment is retrieved successfully.
2. Power Automate receives only the approved relative destination and validated file.
3. Required package/company directories are created if needed.
4. PDF is written beneath `AUTOMATED BID DOWNLOADS`.
5. The downloaded PDF opens successfully from the K Drive.
6. Existing manually maintained BuildingConnected content remains untouched.
7. Re-running the operation does not produce uncontrolled duplicate files.

Only after the single-attachment write is proven should synchronization expand to an entire bid, bid package, project, and finally unattended nightly processing.