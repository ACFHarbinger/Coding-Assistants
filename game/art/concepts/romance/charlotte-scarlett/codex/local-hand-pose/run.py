import json,time,urllib.request
base='http://127.0.0.1:8189'
prompt='Anime illustration, a natural right hand resting gently on a blue sleeve, one distinct thumb and four relaxed fingers, the middle finger longest, the index finger slightly shorter, consistent clean line art and shading.'
for row,strength in ((1,.5),(2,1.0),(3,1.5)):
 g={'1':{'class_type':'CheckpointLoaderSimple','inputs':{'ckpt_name':'Illustrious-XL-v2.0.safetensors'}},'2':{'class_type':'LoadImage','inputs':{'image':'hand-original.png'}},'3':{'class_type':'CLIPTextEncode','inputs':{'text':prompt,'clip':['1',1]}},'4':{'class_type':'CLIPTextEncode','inputs':{'text':'','clip':['1',1]}},'5':{'class_type':'SetLatentNoiseMask','inputs':{'samples':['9',0],'mask':['10',0]}},'9':{'class_type':'VAEEncode','inputs':{'pixels':['2',0],'vae':['1',2]}},'10':{'class_type':'LoadImageMask','inputs':{'image':'hand-mask.png','channel':'alpha'}},'11':{'class_type':'ControlNetLoader','inputs':{'control_net_name':'xinsir_openpose_sdxl.safetensors'}},'12':{'class_type':'LoadImage','inputs':{'image':'hand-pose.png'}},'13':{'class_type':'ControlNetApplyAdvanced','inputs':{'positive':['3',0],'negative':['4',0],'control_net':['11',0],'image':['12',0],'strength':strength,'start_percent':0.,'end_percent':1.}},'6':{'class_type':'KSampler','inputs':{'seed':23,'steps':24,'cfg':5.,'sampler_name':'euler','scheduler':'normal','denoise':.75,'model':['1',0],'positive':['13',0],'negative':['13',1],'latent_image':['5',0]}},'7':{'class_type':'VAEDecode','inputs':{'samples':['6',0],'vae':['1',2]}},'8':{'class_type':'SaveImage','inputs':{'filename_prefix':f'hand_pose_{row}','images':['7',0]}}}
 req=urllib.request.Request(base+'/prompt',data=json.dumps({'prompt':g}).encode(),headers={'Content-Type':'application/json'});pid=json.load(urllib.request.urlopen(req))['prompt_id'];print('submitted',row,pid,flush=True)
 while True:
  time.sleep(2);h=json.load(urllib.request.urlopen(base+'/history/'+pid)).get(pid)
  if h:
   print('result',row,json.dumps({'status':h['status'],'outputs':h['outputs']}),flush=True)
   if h['status']['status_str']!='success':raise SystemExit('generation failed')
   break
