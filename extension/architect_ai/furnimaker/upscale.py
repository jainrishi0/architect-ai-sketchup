"""Enlarge a small picture four times on this computer with Real-ESRGAN (the RRDBNet x4plus network).

A mural or artwork cropped from a room photo is only a few hundred pixels across; stretched over a wall it is soft.
This restores edges and plausible detail. The detail is invented by the network from what the crop shows: it is not
more of the original artwork, and is said so wherever it is used.

Weights: RealESRGAN_x4plus.pth (BSD 3-Clause, github.com/xinntao/Real-ESRGAN, release v0.1.0, 64 MB), downloaded once
with the owner's approval to <FurniMaker home>/upscale/weights. Loaded with torch's weights-only reader (no code is
run from the file). The network is written out here, so nothing else is installed.

    python upscale.py crop.jpg big.jpg            # four times larger
    python upscale.py --selftest                  # the network's shapes, without weights
"""
import argparse
import json
import os
import sys

HOME = os.environ.get('ARCHITECT_AI_FURNIMAKER', r'A:\SKETCHUP\FurniMaker')
WEIGHTS = os.path.join(HOME, 'upscale', 'weights', 'RealESRGAN_x4plus.pth')


def network():
    import torch
    from torch import nn
    import torch.nn.functional as F

    class Dense(nn.Module):  # a residual dense block: five convolutions, each fed all before it
        def __init__(self, feat=64, grow=32):
            super().__init__()
            self.conv1 = nn.Conv2d(feat, grow, 3, 1, 1)
            self.conv2 = nn.Conv2d(feat + grow, grow, 3, 1, 1)
            self.conv3 = nn.Conv2d(feat + 2 * grow, grow, 3, 1, 1)
            self.conv4 = nn.Conv2d(feat + 3 * grow, grow, 3, 1, 1)
            self.conv5 = nn.Conv2d(feat + 4 * grow, feat, 3, 1, 1)
            self.lrelu = nn.LeakyReLU(0.2, inplace=True)

        def forward(self, x):
            x1 = self.lrelu(self.conv1(x))
            x2 = self.lrelu(self.conv2(torch.cat((x, x1), 1)))
            x3 = self.lrelu(self.conv3(torch.cat((x, x1, x2), 1)))
            x4 = self.lrelu(self.conv4(torch.cat((x, x1, x2, x3), 1)))
            return self.conv5(torch.cat((x, x1, x2, x3, x4), 1)) * 0.2 + x

    class RRDB(nn.Module):
        def __init__(self):
            super().__init__()
            self.rdb1, self.rdb2, self.rdb3 = Dense(), Dense(), Dense()

        def forward(self, x):
            return self.rdb3(self.rdb2(self.rdb1(x))) * 0.2 + x

    class RRDBNet(nn.Module):  # the names are the weights file's own
        def __init__(self, blocks=23, feat=64):
            super().__init__()
            self.conv_first = nn.Conv2d(3, feat, 3, 1, 1)
            self.body = nn.Sequential(*[RRDB() for _ in range(blocks)])
            self.conv_body = nn.Conv2d(feat, feat, 3, 1, 1)
            self.conv_up1 = nn.Conv2d(feat, feat, 3, 1, 1)
            self.conv_up2 = nn.Conv2d(feat, feat, 3, 1, 1)
            self.conv_hr = nn.Conv2d(feat, feat, 3, 1, 1)
            self.conv_last = nn.Conv2d(feat, 3, 3, 1, 1)
            self.lrelu = nn.LeakyReLU(0.2, inplace=True)

        def forward(self, x):
            f = self.conv_first(x)
            f = f + self.conv_body(self.body(f))
            f = self.lrelu(self.conv_up1(F.interpolate(f, scale_factor=2, mode='nearest')))
            f = self.lrelu(self.conv_up2(F.interpolate(f, scale_factor=2, mode='nearest')))
            return self.conv_last(self.lrelu(self.conv_hr(f)))

    return RRDBNet()


def enlarge(src, dst, weights=WEIGHTS, limit=1024):
    """src four times larger at dst. {'ok', 'size'} or {'ok': False, 'error'}; a source over `limit` px a side is refused."""
    if not os.path.isfile(weights):
        return {'ok': False, 'error': 'the upscaler\'s weights are not installed'}
    import numpy as np
    import torch
    from PIL import Image
    im = Image.open(src).convert('RGB')
    if max(im.size) > limit:
        return {'ok': False, 'error': f'{im.size[0]} x {im.size[1]} is already large: only a small crop is enlarged'}
    state = torch.load(weights, map_location='cpu', weights_only=True)
    net = network()
    net.load_state_dict(state.get('params_ema') or state.get('params') or state, strict=True)
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    net.eval().to(dev)
    x = torch.from_numpy(np.asarray(im, dtype=np.float32) / 255).permute(2, 0, 1).unsqueeze(0).to(dev)
    pad = 8  # mirrored edges, so the border is not smeared
    x = torch.nn.functional.pad(x, (pad, pad, pad, pad), mode='reflect')
    with torch.no_grad():
        y = net(x)[0, :, pad * 4:-pad * 4, pad * 4:-pad * 4].clamp(0, 1)
    out = Image.fromarray((y.permute(1, 2, 0).cpu().numpy() * 255).round().astype('uint8'))
    out.save(dst, quality=93)
    return {'ok': True, 'size': list(out.size), 'device': dev}


def selftest():
    import torch
    net = network().eval()
    with torch.no_grad():
        y = net(torch.zeros(1, 3, 12, 20))
    keys = list(net.state_dict())
    ok = tuple(y.shape) == (1, 3, 48, 80) and keys[0] == 'conv_first.weight' and 'body.22.rdb3.conv5.bias' in keys and len(keys) == 23 * 3 * 10 + 12
    return {'ok': bool(ok), 'out': list(y.shape), 'tensors': len(keys)}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('src', nargs='?')
    ap.add_argument('dst', nargs='?')
    ap.add_argument('--weights', default=WEIGHTS)
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    res = selftest() if a.selftest else (enlarge(a.src, a.dst, a.weights) if a.src and a.dst else {'ok': False, 'error': 'usage: upscale.py src dst'})
    print(json.dumps(res))
    sys.exit(0 if res.get('ok') else 1)
