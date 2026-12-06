import ast
import unittest
from pathlib import Path

class DiscoveryTests(unittest.TestCase):
    def test_related_destinations_not_repeated(self):
        tree=ast.parse((Path(__file__).resolve().parents[1]/'scripts/build_timelines.py').read_text())
        nodes=[n for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in ('shown_ids','more_candidates') for t in n.targets)]
        nodes.sort(key=lambda n:n.lineno)
        self.assertEqual(len(nodes),2)
        records=[dict(id=x) for x in ('self','related','fresh','ineligible')]
        ns=dict(record=records[0],published_records=records,related=[(1,2,None,records[1])],eligible=lambda x:x['id']!='ineligible')
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'<discovery>','exec'),ns)
        self.assertEqual(ns['more_candidates'],[records[2]])
