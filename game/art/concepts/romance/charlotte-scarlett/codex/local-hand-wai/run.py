import json,time,urllib.request
base='http://127.0.0.1:8189'
prompt='Anime illustration, a natural right hand resting gently on a blue sleeve, one distinct thumb and four relaxed fingers, the middle finger longest, the index finger slightly shorter, consistent clean line art and shading.'
for row,method,denoise in [(1,'mask',.45),(2,'mask',.60),(3,'mask',.75)]:
 g={'1':{'class_type':'CheckpointLoaderSimple','inputs':{'ckpt_name':'WAI-Nsfw-Illustrious-16.safetensors'}},'2':{'class_type':'LoadImage','inputs':{'image':'hand-original.png'}},'3':{'class_type':'CLIPTextEncode','inputs':{'text':prompt,'clip':['1',1]}},'4':{'class_type':'CLIPTextEncode','inputs':{'text':'','clip':['1',1]}},'10':{'class_type':'LoadImageMask','inputs':{'image':'hand-mask.png','channel':'alpha'}},'6':{'class_type':'KSampler','inputs':{'seed':23,'steps':24,'cfg':5.0,'sampler_name':'euler','scheduler':'normal','denoise':denoise,'model':['1',0],'positive':['3',0],'negative':['4',0],'latent_image':['5',0]}},'7':{'class_type':'VAEDecode','inputs':{'samples':['6',0],'vae':['1',2]}},'8':{'class_type':'SaveImage','inputs':{'filename_prefix':f'codex_wai_{row}','images':['7',0]}}}
 if method=='baseline':g['5']={'class_type':'VAEEncodeForInpaint','inputs':{'pixels':['2',0],'vae':['1',2],'mask':['10',0],'grow_mask_by':6}}
 else:
  g['9']={'class_type':'VAEEncode','inputs':{'pixels':['2',0],'vae':['1',2]}}
  g['5']={'class_type':'SetLatentNoiseMask','inputs':{'samples':['9',0],'mask':['10',0]}}
 req=urllib.request.Request(base+'/prompt',data=json.dumps({'prompt':g}).encode(),headers={'Content-Type':'application/json'})
 response=json.load(urllib.request.urlopen(req));pid=response['prompt_id'];print('submitted',row,pid,flush=True)
 while True:
  time.sleep(2);history=json.load(urllib.request.urlopen(base+'/history/'+pid)).get(pid)
  if history:
   print('result',row,json.dumps({'status':history['status'],'outputs':history['outputs']}),flush=True);break
