# TB Penick BuildingConnected Automation

Operational automation for TB Penick's Autodesk BuildingConnected estimating workflows.

## Purpose

This application is responsible for operational BuildingConnected automation, including:

- Retrieving submitted subcontractor bids and attachments.
- Preserving bid revisions.
- Mapping BuildingConnected projects to approved TB Penick Estimating project folders.
- Sending bid files to Power Automate for storage through the On-Premises Data Gateway.
- Supporting estimating communication workflows where appropriate.

## Application Boundary

This application is separate from the `TBPenick-BuildingConnected-Agent` application.

### BuildingConnected Agent

The BuildingConnected Agent provides BuildingConnected data and actions for BidIQ and other AI-assisted workflows.

### BuildingConnected Automation

This application performs unattended operational workflows involving BuildingConnected and TB Penick estimating systems.

Agent functionality should not be added to this repository.

## Architecture

BuildingConnected API

→ Azure Functions

→ Power Automate

→ On-Premises Data Gateway

→ SDGFILE01

→ TB Penick Estimating SMB share

## File System Safety Boundary

Automated BuildingConnected bid downloads may write only beneath:

`Bidding Efforts\Bids Received\BUILDING CONNECTED\AUTOMATED BID DOWNLOADS`

The application must not modify, move, rename, or delete existing manually maintained BuildingConnected content outside this directory.

## Security

- Secrets must not be stored in source code.
- Azure Managed Identity and Key Vault are preferred for secrets and credentials.
- BuildingConnected temporary signed URLs must not be logged.
- Customer file contents must not be logged.
- Power Automate endpoints and Function keys must not be committed to Git.
- `local.settings.json` must remain local.

## Current Status

Initial standalone Azure Functions application created and validated locally.

Health endpoint:

`GET /api/health`

Current response:

```json
{
  "status": "healthy",
  "application": "TBP BuildingConnected Automation"
}