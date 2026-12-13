# Sample chapter fragment

On OpsPulse, the same model scores {{sb:gemma4:12b/baseline/A/pass1}}% on
class A questions with raw SQL and {{sb:gemma4:12b/semantic/A/pass1}}%
with the semantic layer. It answers the same question correctly in all
three runs {{sb:gemma4:12b/semantic/A/pass3}}% of the time.

Each correct answer costs {{sb:gemma4:12b/semantic/all/tokens_per_correct|,.0f}}
tokens and {{sb:gemma4:12b/semantic/all/seconds_per_correct}} seconds.
Of the questions it loses, {{sb:gemma4:12b/semantic/all/refusal_share_of_losses}}%
are refusals or clarifications. Run date: {{sb:@date}}.
