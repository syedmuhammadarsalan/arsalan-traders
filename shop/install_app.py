"""Create the private practice manifest and original green ledger icons."""
import json
import struct
import zlib


def icon(n):
    def chunk(kind, data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data))
    pixels=bytearray()
    for row in range(n):
        pixels.append(0)
        for col in range(n):
            x,y=col*100/n,row*100/n
            color=(16,63,53)
            if 25<=x<75 and 20<=y<80:
                color=(247,247,226)
                if x<34: color=(169,210,140)
                if 41<=x<66 and (32<=y<37 or 46<=y<51 or 60<=y<65):
                    color=(16,63,53)
            pixels.extend(color)
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',n,n,8,2,0,0,0))
            +chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b''))


def build(out):
    icons=[]
    for n in (180,192,512):
        name=f'ledger-{n}.png'
        (out/name).write_bytes(icon(n))
        icons.append(dict(src='/'+name,sizes=f'{n}x{n}',type='image/png'))
    (out/'app.webmanifest').write_text(json.dumps(dict(name='Arsalan Traders Practice',
        short_name='AT Practice',start_url='/',scope='/',display='standalone',
        background_color='#f3f5ee',theme_color='#103f35',icons=icons)))
