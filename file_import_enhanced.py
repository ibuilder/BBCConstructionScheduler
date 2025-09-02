"""
Enhanced File Import/Export with comprehensive Pandas integration.
Supports CSV, JSON, advanced Excel operations, and multiple project management tools.
"""

import pandas as pd
import numpy as np
import json
import csv
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
import logging
from flask import current_app, flash
import requests

class FileImportError(Exception):
    """Custom exception for file import errors."""
    pass

logger = logging.getLogger(__name__)

class EnhancedDataProcessor:
    """Enhanced data processor with comprehensive Pandas integration."""
    
    def __init__(self):
        self.supported_formats = {
            'csv': self._process_csv,
            'json': self._process_json, 
            'xlsx': self._process_excel,
            'xls': self._process_excel,
            'parquet': self._process_parquet,
            'tsv': self._process_tsv
        }
        
    def process_file(self, file_path: str, format_type: str = None) -> pd.DataFrame:
        """Process file and return standardized DataFrame."""
        if format_type is None:
            format_type = Path(file_path).suffix.lower().replace('.', '')
            
        if format_type not in self.supported_formats:
            raise FileImportError(f"Unsupported format: {format_type}")
            
        try:
            return self.supported_formats[format_type](file_path)
        except Exception as e:
            raise FileImportError(f"Error processing {format_type} file: {str(e)}")
    
    def _process_csv(self, file_path: str) -> pd.DataFrame:
        """Process CSV files with intelligent detection."""
        # Try different encodings and separators
        encodings = ['utf-8', 'latin-1', 'cp1252']
        separators = [',', ';', '\t']
        
        for encoding in encodings:
            for sep in separators:
                try:
                    df = pd.read_csv(file_path, encoding=encoding, sep=sep)
                    if len(df.columns) > 1:  # Valid separation found
                        return self._standardize_dataframe(df)
                except:
                    continue
                    
        raise FileImportError("Could not parse CSV file with any encoding/separator combination")
    
    def _process_json(self, file_path: str) -> pd.DataFrame:
        """Process JSON files with flexible structure detection."""
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Handle different JSON structures
        if isinstance(data, list):
            df = pd.json_normalize(data)
        elif isinstance(data, dict):
            if 'data' in data:
                df = pd.json_normalize(data['data'])
            elif 'records' in data:
                df = pd.json_normalize(data['records'])
            else:
                # Flatten the dictionary
                df = pd.json_normalize(data, sep='_')
        else:
            raise FileImportError("Unsupported JSON structure")
            
        return self._standardize_dataframe(df)
    
    def _process_excel(self, file_path: str) -> pd.DataFrame:
        """Process Excel files with multiple sheet support."""
        # Read all sheets and combine if multiple
        excel_file = pd.ExcelFile(file_path)
        
        if len(excel_file.sheet_names) == 1:
            df = pd.read_excel(file_path, sheet_name=0)
        else:
            # Combine multiple sheets with sheet name as prefix
            dfs = []
            for sheet_name in excel_file.sheet_names:
                sheet_df = pd.read_excel(file_path, sheet_name=sheet_name)
                sheet_df['source_sheet'] = sheet_name
                dfs.append(sheet_df)
            df = pd.concat(dfs, ignore_index=True)
            
        return self._standardize_dataframe(df)
    
    def _process_parquet(self, file_path: str) -> pd.DataFrame:
        """Process Parquet files for large dataset support."""
        df = pd.read_parquet(file_path)
        return self._standardize_dataframe(df)
    
    def _process_tsv(self, file_path: str) -> pd.DataFrame:
        """Process TSV (Tab-Separated Values) files."""
        df = pd.read_csv(file_path, sep='\t')
        return self._standardize_dataframe(df)
    
    def _standardize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Standardize DataFrame column names and data types."""
        # Clean column names
        df.columns = df.columns.str.strip().str.lower().str.replace(' ', '_')
        
        # Convert date columns
        date_columns = df.select_dtypes(include=['object']).columns
        for col in date_columns:
            if any(keyword in col for keyword in ['date', 'time', 'created', 'updated']):
                try:
                    df[col] = pd.to_datetime(df[col], errors='ignore')
                except:
                    pass
        
        # Convert numeric columns
        for col in df.select_dtypes(include=['object']).columns:
            if df[col].str.replace('.', '').str.replace('-', '').str.isdigit().all():
                try:
                    df[col] = pd.to_numeric(df[col])
                except:
                    pass
        
        return df

class ProjectManagementIntegrator:
    """Integrator for various project management tools."""
    
    def __init__(self):
        self.integrators = {
            'asana': AsanaIntegrator(),
            'monday': MondayIntegrator(),
            'trello': TrelloIntegrator(),
            'notion': NotionIntegrator(),
            'clickup': ClickUpIntegrator(),
            'smartsheet': SmartsheetIntegrator()
        }
    
    def get_integrator(self, tool_name: str):
        """Get integrator for specific tool."""
        return self.integrators.get(tool_name.lower())
    
    def list_available_integrations(self) -> List[str]:
        """List all available integrations."""
        return list(self.integrators.keys())

class AsanaIntegrator:
    """Asana project management integration."""
    
    def __init__(self, api_token: str = None):
        self.api_token = api_token or os.environ.get('ASANA_API_TOKEN')
        self.base_url = 'https://app.asana.com/api/1.0'
        self.headers = {
            'Authorization': f'Bearer {self.api_token}' if self.api_token else None,
            'Content-Type': 'application/json'
        }
    
    def fetch_projects(self) -> List[Dict]:
        """Fetch projects from Asana."""
        if not self.api_token:
            raise FileImportError("Asana API token not configured")
        
        response = requests.get(f'{self.base_url}/projects', headers=self.headers)
        response.raise_for_status()
        return response.json()['data']
    
    def fetch_tasks(self, project_id: str) -> List[Dict]:
        """Fetch tasks from Asana project."""
        if not self.api_token:
            raise FileImportError("Asana API token not configured")
        
        response = requests.get(
            f'{self.base_url}/projects/{project_id}/tasks',
            headers=self.headers,
            params={'opt_fields': 'name,notes,due_date,completed,assignee,projects'}
        )
        response.raise_for_status()
        return response.json()['data']
    
    def export_to_dataframe(self, project_id: str) -> pd.DataFrame:
        """Export Asana project to DataFrame."""
        tasks = self.fetch_tasks(project_id)
        df = pd.json_normalize(tasks)
        return df

class MondayIntegrator:
    """Monday.com project management integration."""
    
    def __init__(self, api_token: str = None):
        self.api_token = api_token or os.environ.get('MONDAY_API_TOKEN')
        self.api_url = 'https://api.monday.com/v2'
        self.headers = {
            'Authorization': self.api_token if self.api_token else None,
            'Content-Type': 'application/json'
        }
    
    def fetch_boards(self) -> List[Dict]:
        """Fetch boards from Monday.com."""
        query = """
        query {
            boards {
                id
                name
                description
                items {
                    id
                    name
                    column_values {
                        id
                        text
                        value
                    }
                }
            }
        }
        """
        
        response = requests.post(
            self.api_url,
            json={'query': query},
            headers=self.headers
        )
        response.raise_for_status()
        return response.json()['data']['boards']
    
    def export_to_dataframe(self, board_id: str) -> pd.DataFrame:
        """Export Monday.com board to DataFrame."""
        boards = self.fetch_boards()
        board = next((b for b in boards if b['id'] == board_id), None)
        
        if not board:
            raise FileImportError(f"Board {board_id} not found")
        
        # Flatten items and column values
        rows = []
        for item in board['items']:
            row = {'item_id': item['id'], 'item_name': item['name']}
            for col_val in item['column_values']:
                row[f"col_{col_val['id']}"] = col_val['text']
            rows.append(row)
        
        return pd.DataFrame(rows)

class TrelloIntegrator:
    """Trello project management integration."""
    
    def __init__(self, api_key: str = None, api_token: str = None):
        self.api_key = api_key or os.environ.get('TRELLO_API_KEY')
        self.api_token = api_token or os.environ.get('TRELLO_API_TOKEN')
        self.base_url = 'https://api.trello.com/1'
    
    def fetch_boards(self) -> List[Dict]:
        """Fetch boards from Trello."""
        url = f'{self.base_url}/members/me/boards'
        params = {'key': self.api_key, 'token': self.api_token}
        
        response = requests.get(url, params=params)
        response.raise_for_status()
        return response.json()
    
    def fetch_cards(self, board_id: str) -> List[Dict]:
        """Fetch cards from Trello board."""
        url = f'{self.base_url}/boards/{board_id}/cards'
        params = {
            'key': self.api_key,
            'token': self.api_token,
            'fields': 'name,desc,due,dateLastActivity,list'
        }
        
        response = requests.get(url, params=params)
        response.raise_for_status()
        return response.json()
    
    def export_to_dataframe(self, board_id: str) -> pd.DataFrame:
        """Export Trello board to DataFrame."""
        cards = self.fetch_cards(board_id)
        df = pd.json_normalize(cards)
        return df

class NotionIntegrator:
    """Notion project management integration."""
    
    def __init__(self, api_token: str = None):
        self.api_token = api_token or os.environ.get('NOTION_API_TOKEN')
        self.base_url = 'https://api.notion.com/v1'
        self.headers = {
            'Authorization': f'Bearer {self.api_token}' if self.api_token else None,
            'Content-Type': 'application/json',
            'Notion-Version': '2022-06-28'
        }
    
    def fetch_database(self, database_id: str) -> Dict:
        """Fetch Notion database."""
        response = requests.post(
            f'{self.base_url}/databases/{database_id}/query',
            headers=self.headers,
            json={}
        )
        response.raise_for_status()
        return response.json()
    
    def export_to_dataframe(self, database_id: str) -> pd.DataFrame:
        """Export Notion database to DataFrame."""
        data = self.fetch_database(database_id)
        
        # Extract and flatten page properties
        rows = []
        for page in data['results']:
            row = {'page_id': page['id']}
            for prop_name, prop_data in page['properties'].items():
                # Handle different property types
                if prop_data['type'] == 'title' and prop_data['title']:
                    row[prop_name] = prop_data['title'][0]['plain_text']
                elif prop_data['type'] == 'rich_text' and prop_data['rich_text']:
                    row[prop_name] = prop_data['rich_text'][0]['plain_text']
                elif prop_data['type'] == 'number':
                    row[prop_name] = prop_data['number']
                elif prop_data['type'] == 'date':
                    row[prop_name] = prop_data['date']['start'] if prop_data['date'] else None
                else:
                    row[prop_name] = str(prop_data.get(prop_data['type'], ''))
            rows.append(row)
        
        return pd.DataFrame(rows)

class ClickUpIntegrator:
    """ClickUp project management integration."""
    
    def __init__(self, api_token: str = None):
        self.api_token = api_token or os.environ.get('CLICKUP_API_TOKEN')
        self.base_url = 'https://api.clickup.com/api/v2'
        self.headers = {
            'Authorization': self.api_token if self.api_token else None,
            'Content-Type': 'application/json'
        }
    
    def fetch_spaces(self) -> List[Dict]:
        """Fetch spaces from ClickUp."""
        response = requests.get(f'{self.base_url}/team', headers=self.headers)
        response.raise_for_status()
        
        teams = response.json()['teams']
        spaces = []
        for team in teams:
            team_spaces = requests.get(
                f'{self.base_url}/team/{team["id"]}/space',
                headers=self.headers
            )
            spaces.extend(team_spaces.json()['spaces'])
        
        return spaces
    
    def fetch_tasks(self, list_id: str) -> List[Dict]:
        """Fetch tasks from ClickUp list."""
        response = requests.get(
            f'{self.base_url}/list/{list_id}/task',
            headers=self.headers
        )
        response.raise_for_status()
        return response.json()['tasks']
    
    def export_to_dataframe(self, list_id: str) -> pd.DataFrame:
        """Export ClickUp list to DataFrame."""
        tasks = self.fetch_tasks(list_id)
        df = pd.json_normalize(tasks)
        return df

class SmartsheetIntegrator:
    """Smartsheet project management integration."""
    
    def __init__(self, api_token: str = None):
        self.api_token = api_token or os.environ.get('SMARTSHEET_API_TOKEN')
        self.base_url = 'https://api.smartsheet.com/2.0'
        self.headers = {
            'Authorization': f'Bearer {self.api_token}' if self.api_token else None,
            'Content-Type': 'application/json'
        }
    
    def fetch_sheets(self) -> List[Dict]:
        """Fetch sheets from Smartsheet."""
        response = requests.get(f'{self.base_url}/sheets', headers=self.headers)
        response.raise_for_status()
        return response.json()['data']
    
    def fetch_sheet_data(self, sheet_id: str) -> Dict:
        """Fetch sheet data from Smartsheet."""
        response = requests.get(
            f'{self.base_url}/sheets/{sheet_id}',
            headers=self.headers
        )
        response.raise_for_status()
        return response.json()
    
    def export_to_dataframe(self, sheet_id: str) -> pd.DataFrame:
        """Export Smartsheet to DataFrame."""
        sheet_data = self.fetch_sheet_data(sheet_id)
        
        # Extract column names
        columns = [col['title'] for col in sheet_data['columns']]
        column_ids = [col['id'] for col in sheet_data['columns']]
        
        # Extract row data
        rows = []
        for row in sheet_data['rows']:
            row_data = {}
            for cell in row['cells']:
                col_idx = column_ids.index(cell['columnId'])
                col_name = columns[col_idx]
                row_data[col_name] = cell.get('displayValue', '')
            rows.append(row_data)
        
        return pd.DataFrame(rows)

class AdvancedExporter:
    """Advanced data export capabilities with multiple formats."""
    
    def __init__(self):
        self.export_formats = {
            'csv': self._export_csv,
            'json': self._export_json,
            'excel': self._export_excel,
            'parquet': self._export_parquet,
            'html': self._export_html,
            'xml': self._export_xml
        }
    
    def export_data(self, data: Union[pd.DataFrame, List[Dict], Dict], 
                   format_type: str, file_path: str, **kwargs):
        """Export data in specified format."""
        if format_type not in self.export_formats:
            raise FileImportError(f"Unsupported export format: {format_type}")
        
        # Convert data to DataFrame if needed
        if not isinstance(data, pd.DataFrame):
            if isinstance(data, list):
                data = pd.DataFrame(data)
            elif isinstance(data, dict):
                data = pd.DataFrame([data])
            else:
                raise FileImportError("Unsupported data type for export")
        
        return self.export_formats[format_type](data, file_path, **kwargs)
    
    def _export_csv(self, df: pd.DataFrame, file_path: str, **kwargs):
        """Export to CSV with advanced options."""
        kwargs.setdefault('index', False)
        kwargs.setdefault('encoding', 'utf-8')
        df.to_csv(file_path, **kwargs)
        return file_path
    
    def _export_json(self, df: pd.DataFrame, file_path: str, **kwargs):
        """Export to JSON with formatting options."""
        kwargs.setdefault('orient', 'records')
        kwargs.setdefault('indent', 2)
        df.to_json(file_path, **kwargs)
        return file_path
    
    def _export_excel(self, df: pd.DataFrame, file_path: str, **kwargs):
        """Export to Excel with advanced formatting."""
        with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, **kwargs)
            
            # Add formatting if requested
            if kwargs.get('format_table', False):
                worksheet = writer.sheets['Sheet1']
                # Add auto-filter
                worksheet.auto_filter.ref = worksheet.dimensions
                
                # Adjust column widths
                for column in worksheet.columns:
                    max_length = 0
                    column = [cell for cell in column]
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    adjusted_width = (max_length + 2) * 1.2
                    worksheet.column_dimensions[column[0].column_letter].width = adjusted_width
        
        return file_path
    
    def _export_parquet(self, df: pd.DataFrame, file_path: str, **kwargs):
        """Export to Parquet for large datasets."""
        df.to_parquet(file_path, **kwargs)
        return file_path
    
    def _export_html(self, df: pd.DataFrame, file_path: str, **kwargs):
        """Export to HTML with styling."""
        kwargs.setdefault('escape', False)
        kwargs.setdefault('table_id', 'data-table')
        df.to_html(file_path, **kwargs)
        return file_path
    
    def _export_xml(self, df: pd.DataFrame, file_path: str, **kwargs):
        """Export to XML format."""
        root_name = kwargs.get('root_name', 'data')
        row_name = kwargs.get('row_name', 'record')
        
        df.to_xml(file_path, root_name=root_name, row_name=row_name)
        return file_path

# Main enhanced import/export functions
def enhanced_import_file(file_path: str, format_type: str = None) -> pd.DataFrame:
    """Enhanced file import with Pandas processing."""
    processor = EnhancedDataProcessor()
    return processor.process_file(file_path, format_type)

def enhanced_export_data(data: Union[pd.DataFrame, List[Dict], Dict],
                        format_type: str, file_path: str, **kwargs) -> str:
    """Enhanced data export with multiple format support."""
    exporter = AdvancedExporter()
    return exporter.export_data(data, format_type, file_path, **kwargs)

def import_from_project_management_tool(tool_name: str, resource_id: str, 
                                      api_credentials: Dict = None) -> pd.DataFrame:
    """Import data from various project management tools."""
    integrator_manager = ProjectManagementIntegrator()
    integrator = integrator_manager.get_integrator(tool_name)
    
    if not integrator:
        raise FileImportError(f"Unsupported project management tool: {tool_name}")
    
    # Set API credentials if provided
    if api_credentials:
        for key, value in api_credentials.items():
            setattr(integrator, key, value)
    
    return integrator.export_to_dataframe(resource_id)

def data_transformation_pipeline(df: pd.DataFrame, 
                               transformations: List[Dict]) -> pd.DataFrame:
    """Apply data transformation pipeline."""
    for transform in transformations:
        operation = transform['operation']
        params = transform.get('params', {})
        
        if operation == 'filter':
            query = params['query']
            df = df.query(query)
        elif operation == 'rename_columns':
            mapping = params['mapping']
            df = df.rename(columns=mapping)
        elif operation == 'add_calculated_column':
            col_name = params['column_name']
            formula = params['formula']
            df[col_name] = df.eval(formula)
        elif operation == 'group_by':
            group_cols = params['columns']
            agg_funcs = params['aggregations']
            df = df.groupby(group_cols).agg(agg_funcs).reset_index()
        elif operation == 'sort':
            sort_cols = params['columns']
            ascending = params.get('ascending', True)
            df = df.sort_values(sort_cols, ascending=ascending)
    
    return df