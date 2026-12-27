# LinkedIn draft

If two AIs learned from the same images, can one really check the other?

I built MedControl, a toolbox about one question in AI safety: an AI drafts findings from chest X-rays, a person can check only a few, and a second AI flags which ones. What if both make the same mistakes?

I tested it on public X-rays from 1,424 patients, read by public AI models:

• Two models trained on the same images were both wrong on 26.6% of patients. With a monitor trained in another country it was 20.8%.
• When both were wrong, the first pair gave the same wrong answer 71% of the time. That raises no alarm.
• Deciding what to review by learning from other patients beat my hand-written rule: 20.8% wrong releases against 22.9%, with one case in five reviewed.

My simulation had warned that a second monitor can make things worse when review time is scarce. On the real X-rays that harm did not appear. I report that too.

Limits: the human reviewer is simulated, the reference labels come from software that reads reports, and these are older image models, not modern agents. This is research and teaching material, not a medical device.

It runs offline on a laptop, with an interactive dashboard, exact formulas and tests. Critics and collaborators are welcome.

https://github.com/phytophillous

X-rays: NIH ChestX-ray14, NIH Clinical Center (Wang et al., CVPR 2017).

#AISafety #AIControl #MedicalImaging #OpenScience
