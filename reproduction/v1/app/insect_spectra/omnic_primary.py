"""Bounded primary-spectrum reader for this project's SPA files.

Layout reference: SpectroChemPy's public OMNIC interoperability documentation.
This is not a Thermo-certified reader. The numerical payload is independently
checked by a small, model-free R reader in this stage. No vendor transforms run.
"""
from pathlib import Path
import struct, hashlib
import numpy as np

def decode_text(raw):
    raw = raw.split(b'\x00',1)[0]
    for encoding in ('utf-8','gb18030','cp1252'):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return raw.decode('latin1'), 'latin1'

def read_spa(path):
    raw=Path(path).read_bytes()
    if len(raw)<304 or not raw.startswith(b'Spectral Data File'):
        raise ValueError('Unrecognized or truncated SPA fixed header')
    def read(fmt,off):
        if off<0 or off+struct.calcsize(fmt)>len(raw):
            raise ValueError('Numeric field outside file')
        return struct.unpack_from(fmt,raw,off)[0]
    nk=read('<H',294)
    if not 1<=nk<=4096 or 304+16*nk>len(raw):
        raise ValueError('Invalid key table bounds')
    keys=[]
    for i in range(nk):
        q=304+i*16
        k={'key':raw[q],'offset':read('<I',q+2),'length':read('<I',q+6)}
        if k['key'] not in (0,1) and k['offset']+k['length']>len(raw):
            raise ValueError('Block exceeds file bounds')
        keys.append(k)
    headers=[k for k in keys if k['key']==2]
    payloads=[k for k in keys if k['key']==3]
    if len(headers)!=1 or len(payloads)!=1:
        raise ValueError('Expected exactly one primary header and spectrum')
    h=headers[0];d=payloads[0];q=h['offset']
    if h['length']<24:
        raise ValueError('Truncated spectrum header')
    n=read('<I',q+4);xu=raw[q+8];yu=raw[q+12]
    first=read('<f',q+16);last=read('<f',q+20)
    if n<2 or n>10000000 or d['length']!=4*n:
        raise ValueError('Point count and primary payload byte count disagree')
    y_native=np.frombuffer(raw,dtype='<f4',count=n,offset=d['offset']).copy()
    x_native=np.linspace(first,last,n,dtype=np.float64)
    if not np.isfinite(x_native).all() or not (np.all(np.diff(x_native)>0) or np.all(np.diff(x_native)<0)):
        raise ValueError('Non-finite or non-monotone native axis')
    title,encoding=decode_text(raw[30:286])
    order=np.argsort(x_native,kind='stable')
    x=x_native[order]; y=y_native[order].astype(np.float64)
    finite=np.isfinite(y)
    histories=[]
    for k in keys:
        if k['key'] in (4,27):
            text,enc=decode_text(raw[k['offset']:k['offset']+k['length']])
            histories.append({'key':k['key'],'text':text,'encoding':enc})
    metadata={
        'file_sha256':hashlib.sha256(raw).hexdigest(),
        'size_bytes':len(raw),'internal_title':title,'title_encoding':encoding,
        'point_count':n,'x_unit_code':xu,'y_unit_code':yu,
        'axis_native_first':first,'axis_native_last':last,
        'axis_min':float(x[0]),'axis_max':float(x[-1]),
        'axis_native_direction':'descending' if first>last else 'ascending',
        'axis_step':float(np.mean(np.diff(x))),
        'payload_offset':d['offset'],'payload_bytes':d['length'],
        'payload_sha256':hashlib.sha256(y_native.tobytes()).hexdigest(),
        'nonfinite_count':int((~finite).sum()),'nan_count':int(np.isnan(y).sum()),
        'inf_count':int(np.isinf(y).sum()),'all_nan':bool(np.isnan(y).all()),
        'all_zero':bool(np.all(y==0)),
        'constant_finite':bool(finite.any() and np.ptp(y[finite])==0),
        'signal_min':float(np.min(y[finite])) if finite.any() else None,
        'signal_max':float(np.max(y[finite])) if finite.any() else None,
        'sample_scans_header':read('<I',q+36) if h['length']>=40 else None,
        'background_scans_header':read('<I',q+52) if h['length']>=56 else None,
        'raw_timestamp_field':read('<I',296),
        'keys':keys,'embedded_text':histories,
    }
    return metadata,x,y
