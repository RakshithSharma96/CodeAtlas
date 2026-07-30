import type { FileNode } from "@/types/workspace";

export interface TreeDir {
  type: "dir";
  name: string;
  path: string;
  children: TreeEntry[];
    fileCount: number;
}

export interface TreeFile {
  type: "file";
  name: string;
  path: string;
  node: FileNode;
}

export type TreeEntry = TreeDir | TreeFile;

export function buildTree(files: FileNode[]): TreeEntry[] {
  const root: TreeDir = { type: "dir", name: "", path: "", children: [], fileCount: 0 };

  for (const file of files) {
    const parts = file.path.split("/").filter(Boolean);
    let cursor = root;
    for (let i = 0; i < parts.length - 1; i++) {
      const segment = parts[i];
      const dirPath = parts.slice(0, i + 1).join("/");
      let dir = cursor.children.find(
        (c): c is TreeDir => c.type === "dir" && c.name === segment,
      );
      if (!dir) {
        dir = { type: "dir", name: segment, path: dirPath, children: [], fileCount: 0 };
        cursor.children.push(dir);
      }
      cursor = dir;
    }
    cursor.children.push({
      type: "file",
      name: parts[parts.length - 1] ?? file.path,
      path: file.path,
      node: file,
    });
  }

  countAndSort(root);
  return root.children;
}

function countAndSort(dir: TreeDir): number {
  let count = 0;
  for (const child of dir.children) {
    if (child.type === "dir") count += countAndSort(child);
    else count += 1;
  }
  dir.fileCount = count;
  dir.children.sort((a, b) => {
    if (a.type !== b.type) return a.type === "dir" ? -1 : 1;
    return a.name.toLowerCase().localeCompare(b.name.toLowerCase());
  });
  return count;
}

export function ancestorDirs(filePath: string): string[] {
  const parts = filePath.split("/").filter(Boolean);
  const dirs: string[] = [];
  for (let i = 0; i < parts.length - 1; i++) {
    dirs.push(parts.slice(0, i + 1).join("/"));
  }
  return dirs;
}
