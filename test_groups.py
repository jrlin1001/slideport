"""Synthetic group-set tests complement the public image integration test."""
import json
import unittest
from unittest.mock import patch
from test_slideport import stub_data, mock_client
from gateway import Problem, HMS, GROUP_NS, setting_id, metadata, group_sets
from story import plan


def annotation(id=120759, different=False):
    data = [
        dict(name='Lymphocytes',channels=[1,0],channelSettings={
            '0':dict(color='#AA00CC', active=False,window=dict(start=7,end=150)),
            '1':dict(color='#00FF00',active=True),
            '3':dict(color='#FFFFFF',active=True)}),
        dict(name='Myeloid',channels=[0,2],channelSettings={
            '0':dict(color='#0000FF',active=True,window=dict(start=8 if different else 7,end=150)),
            '2':dict(active=False)}),
        dict(name='\x00',channels=[3],channelSettings={'3':dict(active=False)})]
    return dict(ns=GROUP_NS,id=id,textValue=json.dumps(dict(groups=data)))


class Groups(unittest.TestCase):
    def info(self, different=False):
        d = metadata(stub_data(),10)
        d['groupSets'] = group_sets(dict(annotations=[annotation(different=different)]), d['channels'], None)
        d['selectedSet'] = '120759'
        return d

    def test_link_selection(self):
        self.assertEqual(setting_id(HMS+'/pathviewer/viewer/#?slide=10&cgs=120759'),'120759')
        self.assertEqual(setting_id(HMS+'/?cgs=8#?slide=10'),'8')
        for url in ('?cgs=0','?cgs=x','?cgs=1#?cgs=2','?cgs='):
            with self.assertRaises(Problem):
                setting_id(HMS+'/'+url)
        d=self.info()
        response=dict(annotations=[annotation(1),annotation(),dict(ns='unrelated',id=77)])
        self.assertEqual(len(group_sets(response,d['channels'],None)),2)
        self.assertEqual(group_sets(response,d['channels'],'120759'),d['groupSets'])
        with self.assertRaises(Problem):
            group_sets(response,d['channels'],'77')

    def test_membership_and_active(self):
        story,layers,*_=plan(self.info(),dict(title='Export',z=0,t=0,level=0))
        self.assertEqual(len(layers),4)
        a,b,c=story['Groups']
        self.assertEqual([g['Name'] for g in story['Groups']],['Lymphocytes','Myeloid','Unassigned'])
        self.assertEqual(a['OMEROChannelNumbers'],[2,1])
        self.assertEqual(b['OMEROChannelNumbers'],[1,3])
        self.assertEqual(a['Channels'][1],b['Channels'][0])
        self.assertEqual(a['Colors'],['00FF00','AA00CC'])
        self.assertEqual(b['Colors'][0],'0000FF')
        self.assertEqual(a['DisplayWindows'],[[2,200],[7,150]])
        self.assertEqual(a['MosaicChannelActive'],[True,False])
        self.assertEqual(b['MosaicChannelActive'],[True,False])
        self.assertEqual(c['MosaicChannelActive'],[False])
        self.assertTrue(c['PathViewerUnnamed'])
        wp=story['Stories'][0]['Waypoints']
        self.assertEqual([l['on'] for l in wp[0]['MosaicLayers']],[True,False,False,False])
        self.assertEqual([l['on'] for l in wp[1]['MosaicLayers']],[False,True,False,False])
        self.assertFalse(any(l['on'] for l in wp[2]['MosaicLayers']))

    def test_independent_windows(self):
        story,layers,*_=plan(self.info(True),dict(title='Export',z=0,t=0,level=0))
        self.assertEqual(len(layers),5)
        variants=[v for v in layers.values() if v['n']==1]
        self.assertEqual([v['lo'] for v in variants],[7,8])
        self.assertEqual([v['path'] for v in variants],['c1','c1_v2'])
        self.assertNotEqual(story['Groups'][0]['Channels'][1],story['Groups'][1]['Channels'][0])
        self.assertEqual(len(story['Stories'][0]['Waypoints'][0]['MosaicLayers']),5)

    def test_no_silent_substitution(self):
        c=mock_client(HMS)
        link=HMS+'/pathviewer/viewer/#?slide=10&cgs=120759'
        with self.assertRaises(Problem):
            c.inspect(link)
        with patch.object(c,'request',side_effect=[None,stub_data(),Problem('Offline')]):
            with self.assertRaises(Problem):
                c.inspect(link)
        with patch.object(c,'request',side_effect=[None,stub_data(),Problem('Offline')]):
            d=c.inspect('10')
            self.assertIn('groupWarning',d)
            self.assertEqual(d['groupSets'],[])
        with patch.object(c,'request',side_effect=[None,stub_data(),dict(annotations=[annotation(1),annotation()])]):
            d=c.inspect('10')
            self.assertIsNone(d['selectedSet'])
            with self.assertRaises(Problem):
                plan(d,dict(title='Example',z=0,t=0,level=0))
            self.assertEqual(plan(d,dict(title='Example',z=0,t=0,level=0,groupSet='1'))[0]['PathViewerGroupSet'],'1')
        for invalid in ('not json','{"groups":[{"name":"x","channels":[-1]}]}'):
            with self.assertRaises(Problem):
                group_sets(dict(annotations=[dict(annotation(),textValue=invalid)]),d['channels'],'120759')
        c.close()
