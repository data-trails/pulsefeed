import unittest
from source_recovery import expand_uncollected

class ExpandRecoveryTests(unittest.TestCase):
    def test_all_zero_sources_included_but_no_promotion(self):
        sources = {
            'a': {'id':'a','handler':'rss_html','url':'https://a.example','endpoints':{'url':'https://a.example','rss':''}},
            'b': {'id':'b','handler':'manual','url':'https://b.example','endpoints':{'url':'https://b.example'}},
            'c': {'id':'c','handler':'candidate','url':'https://c.example','endpoints':{}},
            'd': {'id':'d','handler':'rss_html','url':'https://d.example','endpoints':{'url':'https://d.example','rss':''}},
        }
        proposal={'sourceId':'a','handler':'rss_html','endpoints':{'url':'https://a.example/new','rss':''}}
        health={'sources':[{'sourceId':'a','itemsFound':0},{'sourceId':'b','itemsFound':0},{'sourceId':'c','itemsFound':0},{'sourceId':'d','itemsFound':2}]}
        result=expand_uncollected([proposal],sources,health)
        self.assertEqual([p['sourceId'] for p in result],['a','b','c'])
        self.assertEqual(result[0],proposal)
        self.assertEqual(result[1]['handler'],'rss_html')
        self.assertEqual(sources['b']['handler'],'manual')
