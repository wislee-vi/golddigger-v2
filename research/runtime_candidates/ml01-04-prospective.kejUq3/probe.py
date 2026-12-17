from prospect import *
d='2026-12-16'
raw,src,h=desk_request(d); rows=parse(raw,d); close,seal=sealed_desk(d)
assert close[:I+1]==rows
out={'session':d,'source':src,'direct_dhan_historical_probe':'empty or provider throttled','eligible_prospective':False,
     'first_epoch':rows[0][0],'last_epoch':rows[-1][0],'rows':len(rows),'transport_sha256':h,'sealed_sha256':seal,
     'exact_same_source_close_parity':True,'all_native_typed_inputs':len(typed_inputs(d,rows)[1]),'orders':False}
print(canonical(out))
