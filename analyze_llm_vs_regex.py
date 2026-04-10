#!/usr/bin/env python3
"""
Analyze LLM vs Regex performance for complex rule structures
"""

import csv
from pathlib import Path
from collections import defaultdict

def analyze_validation_results():
    """Compare Gemini (LLM) vs Regex performance"""

    gemini_file = Path('paper_runs/final_gemini/validation_results.csv')
    regex_file = Path('paper_runs/final_regex/validation_results.csv')

    gemini_data = {}
    regex_data = {}

    # Read Gemini results
    with open(gemini_file, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            app = row['App Name']
            gemini_data[app] = {
                'accuracy': float(row['Accuracy (%)']),
                'total_expected': int(row['Total Expected']),
                'correctly_created': int(row['Correctly Created']),
                'misconfigured': int(row['Misconfigured']),
                'missing': int(row['Missing']),
                'extra': int(row['Extra']),
                'time': row['Time (seconds)']
            }

    # Read Regex results
    with open(regex_file, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            app = row['App Name']
            regex_data[app] = {
                'accuracy': float(row['Accuracy (%)']),
                'total_expected': int(row['Total Expected']),
                'correctly_created': int(row['Correctly Created']),
                'misconfigured': int(row['Misconfigured']),
                'missing': int(row['Missing']),
                'extra': int(row['Extra']),
                'time': row['Time (seconds)']
            }

    # Find common apps
    common_apps = set(gemini_data.keys()) & set(regex_data.keys())

    print(f"{'='*100}")
    print(f"LLM (Gemini) vs REGEX PERFORMANCE ANALYSIS")
    print(f"{'='*100}\n")

    print(f"Total apps analyzed: {len(common_apps)}")
    print(f"Gemini-only apps: {len(gemini_data) - len(common_apps)}")
    print(f"Regex-only apps: {len(regex_data) - len(common_apps)}\n")

    # Calculate overall statistics
    gemini_better = 0
    regex_better = 0
    equal = 0

    gemini_total_acc = []
    regex_total_acc = []

    differences = []

    for app in common_apps:
        g_acc = gemini_data[app]['accuracy']
        r_acc = regex_data[app]['accuracy']

        gemini_total_acc.append(g_acc)
        regex_total_acc.append(r_acc)

        diff = g_acc - r_acc
        differences.append({
            'app': app,
            'gemini_acc': g_acc,
            'regex_acc': r_acc,
            'difference': diff,
            'expected_items': gemini_data[app]['total_expected'],
            'gemini_misc': gemini_data[app]['misconfigured'],
            'regex_misc': regex_data[app]['misconfigured']
        })

        if diff > 0:
            gemini_better += 1
        elif diff < 0:
            regex_better += 1
        else:
            equal += 1

    # Sort by difference
    differences.sort(key=lambda x: abs(x['difference']), reverse=True)

    print(f"{'='*100}")
    print(f"OVERALL STATISTICS")
    print(f"{'='*100}")
    print(f"Gemini average accuracy: {sum(gemini_total_acc)/len(gemini_total_acc):.2f}%")
    print(f"Regex average accuracy: {sum(regex_total_acc)/len(regex_total_acc):.2f}%")
    print(f"\nGemini performed better: {gemini_better} apps ({gemini_better/len(common_apps)*100:.1f}%)")
    print(f"Regex performed better: {regex_better} apps ({regex_better/len(common_apps)*100:.1f}%)")
    print(f"Equal performance: {equal} apps ({equal/len(common_apps)*100:.1f}%)\n")

    # Identify complex apps (high item count, high misconfiguration)
    print(f"{'='*100}")
    print(f"TOP 15 APPS WITH LARGEST PERFORMANCE DIFFERENCES (Complex Rule Structures)")
    print(f"{'='*100}\n")

    for i, diff in enumerate(differences[:15], 1):
        winner = "🟢 GEMINI" if diff['difference'] > 0 else "🔴 REGEX" if diff['difference'] < 0 else "⚪ EQUAL"
        print(f"{i}. {diff['app']}")
        print(f"   Expected Items: {diff['expected_items']}")
        print(f"   Gemini: {diff['gemini_acc']:.1f}% accuracy, {diff['gemini_misc']} misconfigured")
        print(f"   Regex:  {diff['regex_acc']:.1f}% accuracy, {diff['regex_misc']} misconfigured")
        print(f"   Difference: {abs(diff['difference']):.1f}% - {winner}")
        print()

    # Apps where Gemini significantly outperforms Regex (>20% difference)
    print(f"{'='*100}")
    print(f"APPS WHERE LLM SIGNIFICANTLY OUTPERFORMS REGEX (>20% difference)")
    print(f"{'='*100}\n")

    significant_gemini = [d for d in differences if d['difference'] > 20]
    if significant_gemini:
        for i, diff in enumerate(significant_gemini, 1):
            print(f"{i}. {diff['app']}: +{diff['difference']:.1f}% (Gemini: {diff['gemini_acc']:.1f}%, Regex: {diff['regex_acc']:.1f}%)")
    else:
        print("None found\n")

    # Apps where Regex significantly outperforms Gemini
    print(f"\n{'='*100}")
    print(f"APPS WHERE REGEX SIGNIFICANTLY OUTPERFORMS LLM (>20% difference)")
    print(f"{'='*100}\n")

    significant_regex = [d for d in differences if d['difference'] < -20]
    if significant_regex:
        for i, diff in enumerate(significant_regex, 1):
            print(f"{i}. {diff['app']}: {diff['difference']:.1f}% (Regex: {diff['regex_acc']:.1f}%, Gemini: {diff['gemini_acc']:.1f}%)")
    else:
        print("None found\n")

    # Apps with high complexity (many items)
    print(f"\n{'='*100}")
    print(f"COMPLEX APPS (30+ Expected Items)")
    print(f"{'='*100}\n")

    complex_apps = [d for d in differences if d['expected_items'] >= 30]
    complex_apps.sort(key=lambda x: x['expected_items'], reverse=True)

    for i, diff in enumerate(complex_apps[:10], 1):
        winner = "Gemini" if diff['difference'] > 0 else "Regex" if diff['difference'] < 0 else "Equal"
        print(f"{i}. {diff['app']}: {diff['expected_items']} items")
        print(f"   Gemini: {diff['gemini_acc']:.1f}%, Regex: {diff['regex_acc']:.1f}% - Winner: {winner} (+{abs(diff['difference']):.1f}%)")

    # Research question recommendation
    print(f"\n{'='*100}")
    print(f"RESEARCH QUESTION RECOMMENDATION")
    print(f"{'='*100}\n")

    avg_diff = sum(gemini_total_acc) / len(gemini_total_acc) - sum(regex_total_acc) / len(regex_total_acc)

    print("Your current research question:")
    print('"How does the performance of LLM-based extraction compare to regular-expression-based')
    print(' extraction for complex, nested, and non-standard rule structures?"\n')

    print("RECOMMENDATION:")
    if abs(avg_diff) < 5:
        print("✓ Good question! The data shows comparable performance with nuanced differences.")
        print("  Consider refining to: 'Under what conditions does LLM-based extraction outperform")
        print("  regex-based extraction, and vice versa, for IoT rule processing?'\n")
    elif avg_diff > 10:
        print("✓ Excellent question! LLM shows {:.1f}% better average performance.".format(avg_diff))
        print("  Your question is well-suited to the data.\n")
    else:
        print("✓ Consider broadening to include qualitative aspects:")
        print("  'What are the trade-offs between LLM-based and regex-based extraction")
        print("  in terms of accuracy, processing time, and error patterns?'\n")

    return differences

if __name__ == '__main__':
    analyze_validation_results()

