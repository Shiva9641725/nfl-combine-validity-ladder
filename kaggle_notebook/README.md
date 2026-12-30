# Kaggle notebook

`combine-tracking-validity-ladder.ipynb` is the public notebook attached to the writeup. It is
generated, so do not edit it by hand:

```powershell
& "$env:USERPROFILE\.venvs\nfl-bdb-2027\Scripts\python.exe" kaggle_notebook/build_notebook.py
```

The generator writes the repository's `src/` and `scripts/` files into the notebook verbatim (as
collapsed `%%writefile` cells). It then runs the whole pipeline from the raw competition CSVs:

1. Parquet cache
2. Features
3. Measurement checks
4. The seven original pre-registered tests, and the follow-up on linemen's movement in games
5. The six figures
6. A results ledger

## Publishing (done by the user on Kaggle)

1. Open the competition page, choose **Code → New Notebook**, then **File → Import Notebook**, and
   upload the `.ipynb`.
2. Add the competition data (**Add Input → Competition → NFL Big Data Bowl 2027**). The code finds the
   CSVs anywhere under `/kaggle/input`.
3. Choose **Save Version → Save & Run All**. Check that it finishes and the ledger matches the writeup.
4. Set the notebook to **Public**, then paste its URL into the writeup appendix.

The notebook prints aggregates only and never writes raw competition rows to its output.
