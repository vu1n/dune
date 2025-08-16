#!/usr/bin/env python3
"""
Dune Analytics CLI Tool

A command-line utility to execute Dune queries and download results as CSV.
Supports both existing query IDs and raw DuneSQL execution.
"""

import os
import time
import json
import requests
import click
from dotenv import load_dotenv
from typing import Dict, Any, Optional

load_dotenv()


class DuneAPIClient:
    """Client for interacting with the Dune Analytics API."""
    
    def __init__(self, api_key: str):
        if not api_key or not api_key.strip():
            raise ValueError("API key cannot be empty")
        
        self.api_key = api_key.strip()
        self.base_url = "https://api.dune.com/api/v1"
        self.headers = {
            "X-Dune-API-Key": self.api_key,
            "Content-Type": "application/json"
        }
    
    def execute_query(self, query_id: int, parameters: Optional[Dict[str, Any]] = None, 
                     performance: str = "medium") -> str:
        """Execute a query by ID and return execution ID."""
        url = f"{self.base_url}/query/{query_id}/execute"
        
        payload = {
            "performance": performance
        }
        
        if parameters:
            payload["query_parameters"] = parameters
        
        try:
            response = requests.post(url, headers=self.headers, json=payload, timeout=30)
            response.raise_for_status()
        except requests.exceptions.Timeout:
            raise Exception("Request timed out. Please try again.")
        except requests.exceptions.HTTPError as e:
            if response.status_code == 401:
                raise Exception("Authentication failed. Please check your API key.")
            elif response.status_code == 403:
                raise Exception("Access forbidden. You may need an Analyst plan or higher.")
            elif response.status_code == 404:
                raise Exception(f"Query {query_id} not found or not accessible.")
            elif response.status_code == 429:
                raise Exception("Rate limit exceeded. Please wait before retrying.")
            else:
                raise Exception(f"HTTP {response.status_code}: {response.text}")
        except requests.exceptions.RequestException as e:
            raise Exception(f"Network error: {e}")
        
        try:
            result = response.json()
            if "execution_id" not in result:
                raise Exception("Invalid response: missing execution_id")
            return result["execution_id"]
        except json.JSONDecodeError:
            raise Exception("Invalid JSON response from API")
    
    def get_execution_status(self, execution_id: str) -> Dict[str, Any]:
        """Get the status of a query execution."""
        url = f"{self.base_url}/execution/{execution_id}/status"
        
        try:
            response = requests.get(url, headers=self.headers, timeout=30)
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to get execution status: {e}")
        
        try:
            return response.json()
        except json.JSONDecodeError:
            raise Exception("Invalid JSON response from API")
    
    def wait_for_execution(self, execution_id: str, max_wait: int = 300) -> bool:
        """Wait for query execution to complete."""
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            status_data = self.get_execution_status(execution_id)
            state = status_data.get("state")
            
            if state == "QUERY_STATE_COMPLETED":
                return True
            elif state == "QUERY_STATE_FAILED":
                raise Exception(f"Query execution failed: {status_data}")
            
            click.echo(f"Query status: {state}, waiting...")
            time.sleep(5)
        
        raise TimeoutError(f"Query execution timed out after {max_wait} seconds")
    
    def download_csv_by_execution_id(self, execution_id: str) -> str:
        """Download CSV results for a specific execution."""
        url = f"{self.base_url}/execution/{execution_id}/results/csv"
        
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        
        return response.text
    
    def download_csv_by_query_id(self, query_id: int) -> str:
        """Download latest CSV results for a query ID."""
        url = f"{self.base_url}/query/{query_id}/results/csv"
        
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        
        return response.text
    
    def create_query(self, name: str, sql: str, description: str = "", 
                    parameters: Optional[list] = None, is_private: bool = True) -> int:
        """Create a new query from raw SQL and return query ID."""
        url = f"{self.base_url}/query"
        
        payload = {
            "name": name,
            "description": description,
            "query_sql": sql,
            "is_private": is_private
        }
        
        if parameters:
            payload["parameters"] = parameters
        
        response = requests.post(url, headers=self.headers, json=payload)
        response.raise_for_status()
        
        result = response.json()
        return result["query_id"]


def parse_parameters(param_string: str) -> Dict[str, Any]:
    """Parse parameter string in format 'key1=value1,key2=value2'."""
    if not param_string or not param_string.strip():
        return {}
    
    params = {}
    for pair in param_string.split(','):
        pair = pair.strip()
        if not pair:
            continue
            
        if '=' not in pair:
            raise ValueError(f"Invalid parameter format: '{pair}'. Expected 'key=value'")
        
        key, value = pair.split('=', 1)
        key = key.strip()
        value = value.strip()
        
        if not key:
            raise ValueError(f"Empty parameter key in: '{pair}'")
        
        # Try to convert to appropriate type
        try:
            # Try integer
            params[key] = int(value)
        except ValueError:
            try:
                # Try float
                params[key] = float(value)
            except ValueError:
                # Keep as string
                params[key] = value
    
    return params


@click.group()
def cli():
    """Dune Analytics CLI Tool - Execute queries and download CSV results."""
    pass


@cli.command()
@click.option('--query-id', required=True, type=int, help='Dune query ID to execute')
@click.option('--params', default='', help='Query parameters in format key1=value1,key2=value2')
@click.option('--performance', default='medium', type=click.Choice(['medium', 'large']), 
              help='Query performance tier (medium=10 credits, large=20 credits)')
@click.option('--output', default='query_results.csv', help='Output CSV filename')
@click.option('--wait/--no-wait', default=True, help='Wait for execution to complete')
def execute(query_id: int, params: str, performance: str, output: str, wait: bool):
    """Execute a Dune query by ID and download results as CSV."""
    
    api_key = os.getenv('DUNE_API_KEY')
    if not api_key:
        click.echo("Error: DUNE_API_KEY environment variable not set", err=True)
        return
    
    client = DuneAPIClient(api_key)
    
    try:
        # Parse parameters
        parameters = parse_parameters(params)
        if parameters:
            click.echo(f"Executing query {query_id} with parameters: {parameters}")
        else:
            click.echo(f"Executing query {query_id}")
        
        # Execute query
        execution_id = client.execute_query(query_id, parameters, performance)
        click.echo(f"Query started with execution ID: {execution_id}")
        
        if wait:
            # Wait for completion
            click.echo("Waiting for query to complete...")
            client.wait_for_execution(execution_id)
            click.echo("Query completed successfully!")
            
            # Download results
            click.echo("Downloading CSV results...")
            csv_data = client.download_csv_by_execution_id(execution_id)
        else:
            click.echo(f"Use execution ID {execution_id} to check status and download results later")
            return
        
        # Save to file
        with open(output, 'w', newline='', encoding='utf-8') as f:
            f.write(csv_data)
        
        click.echo(f"Results saved to {output}")
        
    except Exception as e:
        click.echo(f"Error: {e}", err=True)


@cli.command()
@click.option('--query-id', required=True, type=int, help='Dune query ID')
@click.option('--output', default='latest_results.csv', help='Output CSV filename')
def download(query_id: int, output: str):
    """Download the latest results for a query ID as CSV."""
    
    api_key = os.getenv('DUNE_API_KEY')
    if not api_key:
        click.echo("Error: DUNE_API_KEY environment variable not set", err=True)
        return
    
    client = DuneAPIClient(api_key)
    
    try:
        click.echo(f"Downloading latest results for query {query_id}...")
        csv_data = client.download_csv_by_query_id(query_id)
        
        # Save to file
        with open(output, 'w', newline='', encoding='utf-8') as f:
            f.write(csv_data)
        
        click.echo(f"Results saved to {output}")
        
    except Exception as e:
        click.echo(f"Error: {e}", err=True)


@cli.command()
@click.option('--sql', required=True, help='Raw DuneSQL query to execute')
@click.option('--name', default='CLI Query', help='Name for the created query')
@click.option('--description', default='Query created via CLI', help='Description for the query')
@click.option('--params', default='', help='Query parameters in format key1=value1,key2=value2')
@click.option('--performance', default='medium', type=click.Choice(['medium', 'large']), 
              help='Query performance tier (medium=10 credits, large=20 credits)')
@click.option('--output', default='sql_results.csv', help='Output CSV filename')
@click.option('--private/--public', default=True, help='Make query private or public')
def run(sql: str, name: str, description: str, params: str, performance: str, 
        output: str, private: bool):
    """Create and execute a query from raw DuneSQL."""
    
    api_key = os.getenv('DUNE_API_KEY')
    if not api_key:
        click.echo("Error: DUNE_API_KEY environment variable not set", err=True)
        return
    
    client = DuneAPIClient(api_key)
    
    try:
        # Parse parameters
        parameters = parse_parameters(params)
        
        click.echo(f"Creating query: {name}")
        click.echo(f"SQL: {sql[:100]}{'...' if len(sql) > 100 else ''}")
        
        # Create query
        query_id = client.create_query(name, sql, description, is_private=private)
        click.echo(f"Query created with ID: {query_id}")
        
        # Execute the newly created query
        if parameters:
            click.echo(f"Executing query with parameters: {parameters}")
        else:
            click.echo("Executing query...")
        
        execution_id = client.execute_query(query_id, parameters, performance)
        click.echo(f"Query started with execution ID: {execution_id}")
        
        # Wait for completion
        click.echo("Waiting for query to complete...")
        client.wait_for_execution(execution_id)
        click.echo("Query completed successfully!")
        
        # Download results
        click.echo("Downloading CSV results...")
        csv_data = client.download_csv_by_execution_id(execution_id)
        
        # Save to file
        with open(output, 'w', newline='', encoding='utf-8') as f:
            f.write(csv_data)
        
        click.echo(f"Results saved to {output}")
        click.echo(f"Query ID {query_id} can be reused for future executions")
        
    except Exception as e:
        click.echo(f"Error: {e}", err=True)


@cli.command()
@click.option('--execution-id', required=True, help='Execution ID to check')
def status(execution_id: str):
    """Check the status of a query execution."""
    
    api_key = os.getenv('DUNE_API_KEY')
    if not api_key:
        click.echo("Error: DUNE_API_KEY environment variable not set", err=True)
        return
    
    client = DuneAPIClient(api_key)
    
    try:
        status_data = client.get_execution_status(execution_id)
        click.echo(f"Execution ID: {execution_id}")
        click.echo(f"Status: {status_data.get('state', 'Unknown')}")
        click.echo(f"Query ID: {status_data.get('query_id', 'Unknown')}")
        
        if 'submitted_at' in status_data:
            click.echo(f"Submitted: {status_data['submitted_at']}")
        
        if status_data.get('state') == 'QUERY_STATE_COMPLETED':
            click.echo("Query completed! You can now download the results.")
        elif status_data.get('state') == 'QUERY_STATE_FAILED':
            click.echo("Query failed.")
            
    except Exception as e:
        click.echo(f"Error: {e}", err=True)


if __name__ == '__main__':
    cli()