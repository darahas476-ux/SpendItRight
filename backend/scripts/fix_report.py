# Usage: python fix_report.py your_report.html
import sys
src=sys.argv[1]
s=open(src,encoding='utf-8').read()
def r(a,b,n=1):
    global s
    if s.count(a)!=n: print('MISS',s.count(a),a[:70]); return
    s=s.replace(a,b)
# code
r('<meta charset="utf-8" />','<meta charset="utf-8" />\n<meta name="viewport" content="width=device-width, initial-scale=1" />')
r('border-collapse: collapse; font-size: 8pt','border-collapse: separate; border-spacing: 0; font-size: 8pt')
r('  ul { margin','''  svg, img { max-width: 100%; }
  td code { white-space: nowrap; }
  a { color: inherit; }
  @media screen { .page.overflowing { outline: 3px solid #dc2626; } }
  @media screen and (max-width: 215mm) { .page { zoom: .48; } }
  ul { margin''')
r('<svg viewBox="0 0 700 175"','<svg role="img" aria-label="Pipeline: brand manager to LLM orchestrator, three agents, optimizer, then living memo" viewBox="0 0 700 175"')
r('</body>','''<script>
  // On screen only: red outline on any A4 page whose content runs into the footer or off the sheet
  addEventListener('load', () => document.querySelectorAll('.page').forEach(p => {
    const foot = p.querySelector('.foot'), last = foot.previousElementSibling;
    p.classList.toggle('overflowing', last.getBoundingClientRect().bottom > foot.getBoundingClientRect().top);
  }));
</script>
</body>''')
for u in ['https://spend-it-right-two.vercel.app/','https://spenditright.onrender.com/health','https://github.com/darahas476-ux/SpendItRight']:
    r(u,f'<a href="{u}">{u}</a>')
r('59,955 cleaned -> 58,517','59,955 cleaned → 58,517')
# numbers and claims
r('remaining 4 picks predicted 3.31M vs <strong>3.63M actual views</strong> (tight calibration!)','remaining 4 picks (5 posts) were forecast at 3.95M and delivered <strong>3.63M actual views</strong> (8% under forecast)')
r('avoided a 4.4M-view error.','cut the error from 4.4M views to 0.5M.')
r('Beats both recent 5-post average (0.4991 vs 0.5225 Log MAE) and <strong>live Gemini guess</strong> on same 39-post sample (0.6738 vs 0.7024).','On Log MAE, beats the recent 5-post average (0.4991 vs 0.5225) and, on a 39-post sample, a <strong>live Gemini guess</strong> (0.6738 vs 0.7024).')
r('Low-history (≤5 posts, n=196)','PyTorch NN, ≤5 posts (n=196)')
r('High-history (&gt;5 posts, n=13,944)','PyTorch NN, &gt;5 posts (n=13,944)')
r('Complete-week category fix raised direction accuracy from 26.7% → <strong>46.2%</strong> (v2).','The complete-week fix raised v2 accuracy from 26.7% to <strong>46.2%</strong>; v3 scores lower at 42.3%.')
r('zero-hallucination Gemini orchestration layer','number-guarded Gemini orchestration layer')
r('One Coherent Experience, Zero Hallucinated Numbers','One Coherent Experience, Computed Numbers')
r('Zero LLM number invention:','No LLM-computed numbers:')
open(src.rsplit('.',1)[0]+'_fixed.html','w',encoding='utf-8').write(s)
print('Done. MISS lines above, if any, were not applied.')