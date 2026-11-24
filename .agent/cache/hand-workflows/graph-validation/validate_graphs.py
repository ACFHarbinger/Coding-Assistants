import copy,json,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parent
URL='http://127.0.0.1:8192/prompt'
PROMPT='Anime illustration, a natural right hand resting gently on a blue sleeve, one distinct thumb and four relaxed fingers, the middle finger longest, the index finger slightly shorter, consistent clean line art and shading.'

def common(checkpoint):
 return {'1':{'class_type':'CheckpointLoaderSimple','inputs':{'ckpt_name':checkpoint}},'2':{'class_type':'LoadImage','inputs':{'image':'compare-original.png'}},'3':{'class_type':'LoadImageMask','inputs':{'image':'compare-mask.png','channel':'alpha'}},'4':{'class_type':'CLIPTextEncode','inputs':{'text':PROMPT,'clip':['1',1]}},'5':{'class_type':'CLIPTextEncode','inputs':{'text':'','clip':['1',1]}},'6':{'class_type':'VAEEncode','inputs':{'pixels':['2',0],'vae':['1',2]}},'7':{'class_type':'SetLatentNoiseMask','inputs':{'samples':['6',0],'mask':['3',0]}}}

def control(checkpoint,control_model,control_image):
 g=common(checkpoint)
 g.update({'8':{'class_type':'ControlNetLoader','inputs':{'control_net_name':control_model}},'9':{'class_type':'LoadImage','inputs':{'image':control_image}},'10':{'class_type':'ControlNetApplyAdvanced','inputs':{'positive':['4',0],'negative':['5',0],'control_net':['8',0],'image':['9',0],'strength':0.7,'start_percent':0.,'end_percent':1.}},'11':{'class_type':'KSampler','inputs':{'seed':23,'steps':24,'cfg':5.,'sampler_name':'euler','scheduler':'normal','denoise':0.75,'model':['1',0],'positive':['10',0],'negative':['10',1],'latent_image':['7',0]}},'12':{'class_type':'VAEDecode','inputs':{'samples':['11',0],'vae':['1',2]}},'13':{'class_type':'SaveImage','inputs':{'images':['12',0],'filename_prefix':'codex_compare'}}})
 return g

def detailer():
 g=common('Illustrious-XL-v2.0.safetensors')
 g.update({'8':{'class_type':'ToBasicPipe','inputs':{'model':['1',0],'clip':['1',1],'vae':['1',2],'positive':['4',0],'negative':['5',0]}},'11':{'class_type':'MaskDetailerPipe','inputs':{'image':['2',0],'mask':['3',0],'basic_pipe':['8',0],'guide_size':768.,'guide_size_for':True,'max_size':1024.,'mask_mode':True,'seed':23,'steps':24,'cfg':5.,'sampler_name':'euler','scheduler':'normal','denoise':0.75,'feather':5,'crop_factor':2.,'drop_size':10,'refiner_ratio':0.2,'batch_size':1,'cycle':1}},'13':{'class_type':'SaveImage','inputs':{'images':['11',0],'filename_prefix':'codex_detailer'}}})
 return g

graphs={'openpose':control('Illustrious-XL-v2.0.safetensors','xinsir_openpose_sdxl.safetensors','compare-pose.png'),'handrefiner':control('sd-v1-5-inpainting.ckpt','control_sd15_inpaint_depth_hand_fp16.safetensors','compare-depth.png'),'detailer':detailer()}
for name,graph in graphs.items():
 (ROOT/(name+'.json')).write_text(json.dumps(graph,indent=2)+'\n')
 test=copy.deepcopy(graph);test['11']['inputs']['seed']=-1
 req=urllib.request.Request(URL,data=json.dumps({'prompt':test}).encode(),headers={'Content-Type':'application/json'})
 try:
  result=json.load(urllib.request.urlopen(req));raise RuntimeError('Unexpected acceptance; job may have queued: '+str(result))
 except urllib.error.HTTPError as e:
  err=json.load(e); errors=err.get('node_errors',{});print(name,json.dumps(errors))
  if set(errors)!={'11'} or any(x.get('type')!='value_smaller_than_min' or x.get('extra_info',{}).get('input_name')!='seed' for x in errors['11']['errors']):raise SystemExit('Validation found issues beyond intentionally invalid seed')
print('All graph inputs accepted except intentional invalid seed; no jobs queued')
