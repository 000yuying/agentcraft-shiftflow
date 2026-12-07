<?php

declare(strict_types=1);

/** 只解析 PHP，不載入或執行受檢查的程式。 */
function localPath(string $base, string $relative): string
{
    if (! preg_match('~^[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)*$~D', $relative)) {
        throw new RuntimeException('規則路徑格式無效。');
    }
    $path = $base;
    foreach (explode('/', $relative) as $part) {
        if (in_array($part, ['.', '..'], true)) {
            throw new RuntimeException('拒絕相對越界路徑。');
        }
        $path .= DIRECTORY_SEPARATOR.$part;
        if (is_link($path)) {
            throw new RuntimeException('拒絕符號連結。');
        }
    }
    $real = realpath($path);
    if (! $real || ! str_starts_with($real, $base.DIRECTORY_SEPARATOR)) {
        throw new RuntimeException('路徑不存在或越界。');
    }

    return $real;
}

function architectureReport(string $root, string $configFile): array
{
    $base = realpath($root);
    $configPath = $base ? localPath($base, $configFile) : false;
    if (! $base || ! $configPath || ! str_starts_with($configPath, $base.DIRECTORY_SEPARATOR) || is_link($base.'/'.$configFile)) {
        throw new RuntimeException('規則路徑無效或越界。');
    }
    $config = json_decode(file_get_contents($configPath), true, flags: JSON_THROW_ON_ERROR);
    if (($config['schemaVersion'] ?? null) !== 1 || empty($config['modules'])) {
        throw new RuntimeException('規則版本或模組清單無效。');
    }
    $modules = $config['modules'];
    $names = array_column($modules, 'name');
    if (count(array_unique($names)) !== count($names)) {
        throw new RuntimeException('模組名稱重複。');
    }
    if (count(array_unique(array_column($modules, 'path'))) !== count($modules)
        || count(array_unique(array_column($modules, 'namespace'))) !== count($modules)) {
        throw new RuntimeException('模組路徑或命名空間重複。');
    }
    $violations = [];
    $edges = [];
    $locations = [];
    $files = 0;
    $digests = [];
    $prefix = static fn (string $name, string $namespace): bool => $name === $namespace || str_starts_with($name, $namespace.'\\');
    foreach ($modules as $module) {
        if (empty($module['name']) || empty($module['path']) || empty($module['namespace']) || ! isset($module['allow'], $module['forbid'])) {
            throw new RuntimeException('模組需具備名稱、路徑、命名空間與依賴規則。');
        }
        if (array_diff($module['allow'], $names)) {
            throw new RuntimeException('允許清單包含未定義模組。');
        }
        $directory = localPath($base, $module['path']);
        if (! $directory || ! str_starts_with($directory, $base.DIRECTORY_SEPARATOR) || is_link($base.'/'.$module['path'])) {
            throw new RuntimeException('模組路徑不存在、越界或為符號連結。');
        }
        $iterator = new RecursiveIteratorIterator(new RecursiveDirectoryIterator($directory, FilesystemIterator::SKIP_DOTS));
        foreach ($iterator as $file) {
            $relative = substr($file->getPathname(), strlen($base) + 1);
            if ($file->isLink()) {
                $violations[] = ['rule' => 'symlink', 'file' => $relative, 'line' => 1, 'message' => '模組內禁止符號連結。'];

                continue;
            }
            if (! $file->isFile() || $file->getExtension() !== 'php') {
                continue;
            }
            $files++;
            $digests[$relative] = hash_file('sha256', $file->getPathname());
            try {
                $tokens = token_get_all(file_get_contents($file->getPathname()), TOKEN_PARSE);
            } catch (ParseError) {
                $violations[] = ['rule' => 'syntax', 'file' => $relative, 'line' => 1, 'message' => 'PHP 語法無法解析。'];

                continue;
            }
            $namespace = null;
            $readingNamespace = false;
            foreach ($tokens as $token) {
                if (! is_array($token)) {
                    if ($token === ';' || $token === '{') {
                        $readingNamespace = false;
                    }

                    continue;
                }
                [$kind, $value, $line] = $token;
                if ($kind === T_NAMESPACE) {
                    $readingNamespace = true;

                    continue;
                }
                if (! in_array($kind, [T_NAME_QUALIFIED, T_NAME_FULLY_QUALIFIED, T_STRING], true)) {
                    continue;
                }
                $name = ltrim($value, '\\');
                if ($readingNamespace) {
                    $namespace = $name;

                    continue;
                }
                foreach ($module['forbid'] as $forbidden) {
                    if ($prefix($name, $forbidden)) {
                        $violations[] = ['rule' => 'forbidden-dependency', 'file' => $relative, 'line' => $line, 'message' => $module['name'].' 不可依賴 '.$forbidden];
                    }
                }
                foreach ($modules as $target) {
                    if ($target['name'] === $module['name'] || ! $prefix($name, $target['namespace'])) {
                        continue;
                    }
                    $edges[$module['name']][$target['name']] = true;
                    $locations[$module['name']][$target['name']] = ['file' => $relative, 'line' => $line];
                    if (! in_array($target['name'], $module['allow'], true)) {
                        $violations[] = ['rule' => 'layer-direction', 'file' => $relative, 'line' => $line, 'message' => $module['name'].' 不可依賴 '.$target['name']];
                    }
                }
            }
            if (! $namespace || ! $prefix($namespace, $module['namespace'])) {
                $violations[] = ['rule' => 'namespace-owner', 'file' => $relative, 'line' => 1, 'message' => '檔案命名空間與模組所有權不同。'];
            }
        }
    }
    $visit = function (string $node, array $path) use (&$visit, &$violations, $edges, $locations): void {
        if (in_array($node, $path, true)) {
            $location = $locations[end($path)][$node];
            $violations[] = ['rule' => 'module-cycle', 'file' => $location['file'], 'line' => $location['line'], 'message' => implode(' → ', [...$path, $node])];

            return;
        }
        foreach (array_keys($edges[$node] ?? []) as $next) {
            $visit($next, [...$path, $node]);
        }
    };
    foreach ($names as $name) {
        $visit($name, []);
    }
    if ($files === 0) {
        throw new RuntimeException('未檢查任何 PHP 檔案，不可宣稱通過。');
    }
    ksort($digests);
    $sourceDigest = hash('sha256', json_encode($digests, JSON_THROW_ON_ERROR).file_get_contents($configPath));

    return ['sourceDigest' => $sourceDigest, 'ruleDigest' => hash_file('sha256', __FILE__), 'schemaVersion' => 1, 'standardVersion' => '0.2.0', 'tool' => 'php-token-boundaries', 'runtime' => PHP_VERSION, 'checkedFiles' => $files, 'modules' => $names, 'dependencies' => $edges, 'status' => $violations ? 'failed' : 'passed', 'violations' => $violations];
}

try {
    if ($argc !== 3) {
        throw new RuntimeException('用法：php php-architecture.php 專案根目錄 規則相對路徑');
    }
    $report = architectureReport($argv[1], $argv[2]);
    echo json_encode($report, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT | JSON_THROW_ON_ERROR).PHP_EOL;
    exit($report['status'] === 'passed' ? 0 : 1);
} catch (Throwable) {
    echo json_encode(['schemaVersion' => 1, 'status' => 'error', 'message' => '檢查無法完成，請核對工具用法、規則、路徑及 PHP 版本。'], JSON_UNESCAPED_UNICODE).PHP_EOL;
    exit(2);
}
