"""Bounded samples plus full ordered binary digests, avoiding huge trace JSON."""
from collections import Counter,deque
import hashlib,struct

class Stream:
    def __init__(self,full=False):
        self.ih=hashlib.sha256();self.mh=hashlib.sha256();self.icount=0;self.mcount=0
        self.hist=Counter();self.operations=Counter();self.head=[];self.tail=deque(maxlen=16)
        self.memory_head=[];self.memory_tail=deque(maxlen=16);self.full=[] if full else None
        self.memory_full=[] if full else None
    def instruction(self,pc,size,registers):
        self.ih.update(struct.pack('<18I',pc,size,*registers));self.icount+=1;self.hist[pc]+=1
        value=dict(pc=pc,size=size,registers_before=registers)
        if len(self.head)<16:self.head.append(value)
        self.tail.append(value)
        if self.full is not None:self.full.append(value)
    def memory(self,pc,address,size,write,allowed,value,before):
        self.mh.update(struct.pack('<BBIIII',int(write),int(allowed),pc,address,size,value)+before)
        self.mcount+=1;self.operations['write' if write else 'read']+=1
        item=dict(pc=pc,address=address,size=size,operation='write' if write else 'read',allowed=allowed,value=value,before_hex=before.hex())
        if len(self.memory_head)<16:self.memory_head.append(item)
        self.memory_tail.append(item)
        if self.memory_full is not None:self.memory_full.append(item)
    def result(self):
        return dict(instruction_count=self.icount,instruction_sha256=self.ih.hexdigest(),pc_histogram=dict(self.hist),
            memory_count=self.mcount,memory_sha256=self.mh.hexdigest(),memory_operations=dict(self.operations),
            first=self.head,last=list(self.tail),memory_first=self.memory_head,memory_last=list(self.memory_tail),
            full_trace=self.full,full_memory=self.memory_full,
            encoding=dict(instruction='<18I: PC,size,r0..r12,SP,LR,CPSR',
                memory='<BBIIII: write,allowed,PC,address,size,value; then size raw before bytes',endianness='little'))
