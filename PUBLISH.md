# Publish Seamline on GitHub

## Upload from your browser

1. Download and extract **Seamline_GitHub_English_v2.zip**. Open the extracted `Seamline` folder. You should see `README.md`, `CHATGPT_PROMPT.md`, `Seamline.cmd`, and `examples/` immediately inside.
2. Open [New repository](https://github.com/new). Select your GitHub account as the owner, use `seamline` as the repository name, and choose **Public** if you're ready to share it. Leave **Add README**, **Add .gitignore**, and **Choose a license** unset for this upload; the package already includes a README and .gitignore. You can choose a license later. Click **Create repository**.
3. On the empty repository's setup page, click **uploading an existing file**. If the repository already has files, use **Add file → Upload files** instead.
4. In File Explorer, select the **contents** of the extracted `Seamline` folder and drag them into GitHub's upload area. Include the whole `examples` folder. Don't drop the outer `Seamline` folder or the ZIP itself. The upload list should show `README.md` and `CHATGPT_PROMPT.md` at the repository root, and paths like `examples/sample.jpg` under `examples/`. If you ran the app from this folder, don't upload `.venv`, private photos, or your personal results.
5. Enter `Add Seamline app, examples, and ChatGPT prompt` as the commit message. Commit to `main` if GitHub offers that option for your new repository. If it requires a new branch, open and merge the pull request to put the files on `main`.
6. Open the repo home page. Check that the README renders and its ChatGPT prompt link opens. Test the public repo URL in a private window before posting it on X.

Official reference: [Create a repository](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-new-repository) and [upload files in GitHub](https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository#adding-a-file-to-a-repository-on-github).

## X post draft

Use after the repository is public. Attach the video natively and replace the placeholder with your actual repository URL.

> Can you piece a torn note back together from one photo?
>
> I built Seamline to try it. It matches paper edges, shows the assembly, and runs OCR on the result.
>
> It got all 6 pieces and both lines on my printed test. Handwriting is still harder.
>
> Code + ChatGPT prompt: [GitHub link]

If you add a short note below the video, use: **The clip is a visualization. The repo includes the photo and test you can run yourself.**
