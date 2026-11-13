"""CPU-only synthetic decoding checks for greedy limits and EOS stopping."""
import torch
from gold_prefix_probe import generate,TOKEN_IDS,VOCAB


class Fixed(torch.nn.Module):
    def __init__(self, token):super().__init__();self.token=token
    def forward(self,x):
        logits=torch.zeros((len(x),x.shape[1],len(VOCAB)));logits[:,-1,self.token]=10
        return logits


contexts=[[1,2,3],[3,2,1]]
eos=generate(Fixed(TOKEN_IDS['EOS']),contexts,4,'cpu')
assert all(x==[TOKEN_IDS['EOS']] and score<0 for x,score in eos)
digits=generate(Fixed(TOKEN_IDS['0']),contexts,4,'cpu')
assert all(x==[TOKEN_IDS['0']]*4 and score<0 for x,score in digits)
print('Synthetic greedy limit and EOS stopping passed')
