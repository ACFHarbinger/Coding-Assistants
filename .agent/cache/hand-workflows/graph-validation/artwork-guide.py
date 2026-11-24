from pathlib import Path
import cv2 as cv
import numpy as np
root=Path(__file__).resolve().parent.parent
p=root/'runtime/input'
im=cv.imread(str(p/'compare-original.png'))
plate=cv.imread(str(p/'sleeve-trial-plate.png'))
y,x=np.indices(im.shape[:2])
b,g,r=cv.split(im.astype(float))
roi=(x>231)&(x<525)&(y>187)&(y<650)&(y+0.9*x<1040)
skin=roi&(r>1.22*b)&(r>1.12*g)&(g<1.5*b)
mask=np.where(roi,cv.GC_PR_BGD,cv.GC_BGD).astype('uint8')
mask[skin]=cv.GC_PR_FGD
mask[(x-418)**2+(y-480)**2<30**2]=cv.GC_FGD
cv.grabCut(im,mask,None,np.zeros((1,65)),np.zeros((1,65)),5,cv.GC_INIT_WITH_MASK)
alpha=((mask%2)*255).astype('uint8')
# Map wrist, middle fingertip and thumb tip to the approved orientation.
transform=cv.getAffineTransform(np.float32([[445,603],[308,228],[259,431]]),np.float32([[458,610],[300,224],[635,469]]))
# An affine warp of all three points can shear the palm severely. Use a
# reflected similarity fixed by wrist and middle fingertip instead.
v=np.array([308,228])-np.array([445,603]); w=np.array([300,224])-np.array([458,610])
V=np.column_stack([v,[-v[1],v[0]]]); W=np.column_stack([w,[w[1],-w[0]]])
A=W@np.linalg.inv(V); transform=np.column_stack([A,[458,610]-A@[445,603]])
fg=cv.warpAffine(im,transform,(768,768))
a=cv.warpAffine(alpha,transform,(768,768))
layer=np.dstack([fg,a]);cv.imwrite(str(p/'artwork-cutout.png'),layer)
f=a[:,:,None]/255
cv.imwrite(str(p/'artwork-guide.png'),np.uint8(fg*f+plate*(1-f)))
# Piecewise placement holds the wrist seam and puts each fingertip at its landmark.
from scipy.spatial import Delaunay
src=np.float32([[259,432],[290,470],[335,510],[263,349],[319,400],[360,449],[278,277],[345,345],[395,398],[310,230],[375,301],[423,369],[415,200],[452,292],[460,371],[400,626],[481,569],[419,495]])
dst=np.float32([[635,469],[592,481],[544,525],[425,221],[446,327],[459,428],[300,224],[354,335],[400,441],[260,263],[308,375],[353,471],[186,360],[258,441],[319,509],[412,641],[504,581],[448,514]])
# Outer anchors bound the interpolation for outlines and nails.
src=np.vstack([src,[[180,135],[515,135],[540,700],[180,700]]]); dst=np.vstack([dst,[[703,125],[110,114],[140,688],[693,696]]])
tri=Delaunay(dst); q=np.stack([x,y],-1); si=tri.find_simplex(q); t=tri.transform[si]; uv=np.einsum('...ij,...j->...i',t[:,:,:2,:],q-t[:,:,2,:])
weights=np.dstack([uv,1-uv.sum(axis=2)]); coords=np.einsum('...i,...ij->...j',weights,src[tri.simplices[si]]).astype('float32')
fg=cv.remap(im,coords,None,cv.INTER_LINEAR); a=cv.remap(alpha,coords,None,cv.INTER_LINEAR); a[si<0]=0
f=a[:,:,None]/255
cv.imwrite(str(p/'artwork-landmark-guide.png'),np.uint8(fg*f+plate*(1-f)))
