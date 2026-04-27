import networkx as nx
from pathlib import Path

from typing import Dict, List

class Graph:
    def __init__(self):
        self.graph: nx.Graph = nx.Graph()
    
    def __add__(self, other: nx.Graph):
        graph = Graph()
        graph.graph = nx.compose(self.graph, other.graph)
        return graph

class DirGraph(Graph):
    def __init__(self, repo_structure: Dict[str, Dict[str, List[str]]]):
        super().__init__()
        for dir_path, contents in repo_structure.items():
            self.graph.add_node(dir_path, type="dir", path=dir_path)
            for dir in contents["dirs"]:
                self.graph.add_node(dir, type="dir", path=dir)
                self.graph.add_edge(dir_path, dir, type="dir_contains", father=dir_path, child=dir)
            for file in contents["files"]:
                self.graph.add_node(file, type="file", path=file)
                self.graph.add_edge(dir_path, file, type="dir_contains", father=dir_path, child=file)

class ImportGraph(Graph):
    def __init__(self):
        super().__init__()
    
    def add_import(self, file_path: str, import_path_list: List[str]):
        self.graph.add_node(file_path, type="file", path=file_path)
        for import_path in import_path_list:
            self.graph.add_node(import_path, type="file", path=import_path)
            self.graph.add_edge(file_path, import_path, type="import", father=file_path, child=import_path)
            