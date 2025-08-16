# Dune CLI Tool

A command-line utility to execute Dune Analytics queries and download results as CSV.

## Features

- Execute existing Dune queries by ID with custom parameters
- Create and execute new queries from raw DuneSQL (requires Analyst plan)
- Download query results as CSV files
- Monitor query execution status
- Support for query parameters and performance tiers

## Installation

```bash
uv add requests click python-dotenv
```

## Configuration

Create a `.env` file with your Dune API key:

```
DUNE_API_KEY=your_api_key_here
```

## Usage

### Execute an existing query
```bash
python dune-cli.py execute --query-id 12345 --params "param1=value1,param2=value2" --output results.csv
```

### Download latest results
```bash
python dune-cli.py download --query-id 12345 --output latest.csv
```

### Execute raw SQL (requires Analyst plan)
```bash
python dune-cli.py run --sql "SELECT * FROM ethereum.transactions LIMIT 100" --output custom.csv
```

### Check execution status
```bash
python dune-cli.py status --execution-id abc123
```

## Commands

- `execute`: Execute a query by ID with optional parameters
- `download`: Download the latest results for a query
- `run`: Create and execute a query from raw SQL
- `status`: Check the status of a query execution

## Parameters

Parameters should be provided in the format `key1=value1,key2=value2`. The tool automatically detects data types (integer, float, or string).

## Performance Tiers

- `medium`: 10 credits per execution (default)
- `large`: 20 credits per execution

## Example

```bash
# Test with the MrBeast query
python dune-cli.py execute \
  --query-id 5638128 \
  --params "contract_address=G1DXVVmqJs8Ei79QbK41dpgk2WtXSGqLtx9of7o8BAGS,start_date=2025-08-13,end_date=2025-08-16" \
  --output mrbeast_data.csv
```