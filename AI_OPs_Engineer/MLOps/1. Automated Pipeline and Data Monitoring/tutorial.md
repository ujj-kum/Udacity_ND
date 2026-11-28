### DVC


It is git for dataset. Tracks every version of ds used

-  `dvc init`: Use this command from a folder where git parent folder is present or else
- `dvc init --subdir`

Both of them will create 

1. A folder .dvc
    
2.  .dvcignore

- `dvc repro` runs the dvc.yaml file 