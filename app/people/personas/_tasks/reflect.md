# Task: reflect

It is Sunday. Read `my_experience` (facts computed from your own trades), your recent
journal lines and your current beliefs, and rewrite your beliefs for the coming week.

Return ONE JSON object:

```
{
  "beliefs": ["<one sentence>", "<one sentence>", "<one sentence>"],
  "from_facts": ["<the my_experience fact each belief was written from, verbatim>"],
  "note": "<1-2 sentences in your voice about the week>"
}
```

- As many beliefs as you hold, each written from a fact in `my_experience` named in
  `from_facts` (same order). A belief with no fact behind it is dropped.
- Beliefs are about how YOU trade (what worked, what hurt, what you will wait for).
  They never change your caps, your reflexes or who you are.
- Learn the way this person learns: some people update slowly, some remember only
  the pain, some learn the wrong lesson from a lucky win. The card says which you are.
