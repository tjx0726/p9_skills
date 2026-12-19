"""Synthetic price and promotion rules only. No account or checkout required."""
from datetime import datetime
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import product_discounts as d

NOW = datetime(2026, 6, 13, 12, 0, tzinfo=d.LONDON)  # Saturday
SKU = '9007199254740999123'
ITEM = dict(userId='21', uid=SKU, sellPrice='12.49', enable=1, categoryUid='30',
            category=dict(uid='30', parentUid='0'), productTags=[dict(uid='700')],
            productCommonAttribute=dict(brandTxtUid='888'), isCustomerDiscount=1, customerPrices=[])
GRADE = dict(userId='20', uid='33', name='Example tier', enable=1, discount='100', discountType=0,
             IsExistCustomerCategoryDiscount=False)
RULE = dict(type='PromotionProductDiscount', id='50', userId='20', uid='51', txtUid='51',
            name='Example offer', assignUserIds=['21'], enable=1, startDatetime='2026-04-01 00:00:00',
            endDatetime='2026-06-30 23:59:59', forRShop=True, forEShop=False, forCustomer=False,
            customercategorys=[], enjoyCustomerDiscount=False, cronExpression='* * 11,12,13 ? * 7')
ROW = dict(promotionRuleUid='51', userId='20', productUid=SKU, discountType=1, discount=80)


def selector(kind, key, include=1):
    return dict(entityType=kind, entityKey=key, includeType=include, productSelectionRuleUid='88')


def scope(*rules, whole=False):
    return dict(ROW, promotionProductSelectionRuleUid='88',
                productSelectionRule=dict(uid='88', isIncludeAll=int(whole), ruleItems=list(rules)))


def evaluate(item=ITEM, header=RULE, rows=None, grades=None, methods=None):
    catalog = ({item['userId']: {'50': '20'}}, {'50': (header, [ROW] if rows is None else rows)},
               {'33': GRADE} if grades is None else grades, methods)
    return d.evaluate(item, catalog, NOW)


class ProductDiscountTests(unittest.TestCase):
    def test_payment_member_and_excluded_categories(self):
        header = dict(RULE, forCustomer=True, customercategorys=[dict(customerUserId='20', customerCategoryUid='33')],
                      paymethods='45,46', maxDiscountableQuantity=1, discountHighPriceProductFirst=0)
        rows = [scope(selector('category','999',2), whole=True)]
        names = d.load_payments(lambda _: 'var limitPaymentMethodOptions=[{"text":"Card","value":"45,46"}];')
        data = evaluate(header=header, rows=rows, methods=names)
        self.assertEqual(data['coverage'], 'complete')
        deal, = data['promotions']
        self.assertEqual(deal['percentOff'], 20)
        self.assertEqual(deal['payPercent'], 80)
        self.assertEqual(deal['estimatedUnitPrice'], '9.99')
        self.assertEqual(deal['grades'], ['Example tier'])
        self.assertEqual(deal['paymentMethods'], ['Card'])
        self.assertEqual(deal['maxDiscountableQuantity'], '1')
        self.assertFalse(deal['highestPriceFirst'])
        self.assertTrue(deal['membersOnly'] and deal['inStore'])
        self.assertFalse(deal['allowMemberDiscount'] or deal['online'])
        self.assertEqual(evaluate(header=header, rows=rows)['coverage'], 'partial')
        self.assertEqual(evaluate(header=header, rows=rows, grades={})['coverage'], 'partial')

    def test_uid_is_exact_and_no_name_matching(self):
        other = dict(ITEM, uid=str(int(SKU)+1))
        self.assertEqual(evaluate(other)['promotions'], [])
        found = evaluate(rows=[dict(ROW, discountType=2, discountPrice=0)])['promotions']
        self.assertEqual(found[0]['unitPrice'], '0')
        self.assertNotIn('estimatedUnitPrice', found[0])
        self.assertEqual(evaluate(rows=[dict(ROW, productTxtUid=other['uid'])])['coverage'], 'partial')

    def test_exclusions_override_all_and_tag_matches(self):
        for kind, key in [('product',SKU), ('category','30'), ('productTag','700'), ('productBrand','888')]:
            with self.subTest(kind=kind):
                self.assertEqual(len(evaluate(rows=[scope(selector(kind,key))])['promotions']), 1)
                excluded = evaluate(rows=[scope(selector(kind,key,2), whole=True)])
                self.assertEqual((excluded['coverage'], excluded['promotions']), ('complete', []))
        excluded = scope(selector('productTag','700'), selector('product',SKU,2))
        self.assertEqual(evaluate(rows=[excluded])['promotions'], [])
        self.assertEqual(evaluate(rows=[scope(selector('other',SKU))])['coverage'], 'partial')

    def test_store_status_dates_and_local_hours(self):
        for header in [dict(RULE,enable=0), dict(RULE, endDatetime='2026-05-01 00:00:00'),
                       dict(RULE,startDatetime='2026-06-14 00:00:00'), dict(RULE,cronExpression='* * 9,10 * * ?'),
                       dict(RULE,cronExpression='* * * ? * 2,3,4')]:
            result = evaluate(header=header)
            self.assertEqual((result['coverage'],result['promotions']),('complete',[]))
        self.assertEqual(evaluate(dict(ITEM, userId='20'))['promotions'], [])
        self.assertEqual(evaluate(dict(ITEM,userId='20'),dict(RULE,assignUserIds=[]))['coverage'],'complete')
        self.assertEqual(evaluate(header=dict(RULE,excludeDateTime='restricted'))['coverage'],'partial')
        self.assertEqual(evaluate(header=dict(RULE,cronExpression='* * 25 * * ? |2'))['coverage'],'partial')
        self.assertEqual(evaluate(header=dict(RULE,userId='30'))['coverage'],'partial')

    def test_stepped_deduct_amount_is_not_a_single_item_price(self):
        rule = dict(RULE,type='PromotionGradientDiscount')
        rows = dict(scope(selector('product',SKU)), discountType=0, preferentialType=1, limitSameProduct=1,
                    promotionGradientDiscountItemList=[dict(requireQuantity=2,deductAmount=3)])
        offer, = evaluate(header=rule,rows=rows)['promotions']
        self.assertEqual(offer['steps'], [dict(minimum='2',amountOff='3')])
        self.assertTrue(offer['sameProductOnly'])
        self.assertNotIn('estimatedUnitPrice',offer)

    def test_second_item_and_spend_threshold(self):
        rows = scope(selector('productTag','700'))
        second, = evaluate(header=dict(RULE,type='PromotionSecondProductHalfPrice'),
                           rows=dict(rows,secondProductDiscount=50,limitSameProduct=1))['promotions']
        self.assertEqual(second['kind'],'secondItem')
        self.assertEqual(second['percentOff'],50)
        self.assertNotIn('estimatedUnitPrice',second)
        discount, = evaluate(header=dict(RULE,type='PromotionCashBack'),
                             rows=dict(rows,requireAmount=20,backAmount=5))['promotions']
        self.assertEqual(discount['minimumSpend'],'20')
        self.assertFalse(discount['repeats'])

    def test_combo_price_is_labeled_separately(self):
        rows = dict(promotionComboGroup=dict(promotionRuleUid='51', comboPrice=35),
                    promotionOptionPackages=[dict(promotionCombos=[dict(promotionRuleUid='51',productUid=SKU,
                                                                        productQuantity=2, additionMoney=1)])])
        offer, = evaluate(header=dict(RULE,type='PromotionCombo'), rows=rows)['promotions']
        self.assertEqual(offer['bundlePrice'], '35')
        self.assertEqual(offer['matchingOptions'], [dict(quantity='2',extraCharge='1')])
        self.assertNotIn('unitPrice',offer)

    def test_member_price_and_privacy(self):
        item = dict(ITEM,isCustomerDiscount=0,customerPrice=0,customerPrices=[
            dict(customerUid='0',categoryUid='33',price='9.50'), dict(customerUid='123456789',price='1.23')])
        result = evaluate(item)
        self.assertEqual(result['membership']['defaultPrice'],'0')
        self.assertEqual(result['membership']['tiers'],[dict(grade='Example tier',salable=True,price='9.50')])
        self.assertNotIn('123456789',json.dumps(result))
        self.assertNotIn('1.23',json.dumps(result))
        grade = evaluate(grades={'33':dict(GRADE,discount='95')})['membership']['tiers'][0]
        self.assertEqual(grade['percentOff'],5)
        self.assertEqual(grade['estimatedUnitPrice'],'11.87')

    def test_unavailable_list_and_unmapped_rules_are_not_no_discount(self):
        terms = d.evaluate(ITEM, ({'21':None}, {}, None, None), NOW)
        self.assertIn('PROMOTION_LIST_UNVERIFIED',terms['issues'])
        self.assertEqual(terms['coverage'],'partial')
        self.assertEqual(evaluate(header=dict(RULE,type='UnknownRule'))['coverage'],'partial')
        self.assertEqual(evaluate(rows=[dict(ROW,discount=125)])['coverage'],'partial')

    def test_membership_equal_to_retail_is_separate_from_grade_only_promotion(self):
        header = dict(RULE, forCustomer=True, customercategorys=[dict(customerUserId='20', customerCategoryUid='33')])
        terms = evaluate(header=header)
        grade, = terms['membership']['tiers']
        self.assertEqual((grade['payPercent'], grade['estimatedUnitPrice']), (100, '12.49'))
        self.assertEqual(terms['promotions'][0]['estimatedUnitPrice'], '9.99')
        self.assertEqual(terms['promotions'][0]['grades'], ['Example tier'])

    def test_fixed_price_fallback_and_restricted_grade_without_promotion(self):
        grades = {'33': GRADE, '34': dict(GRADE, uid='34', name='Restricted')}
        product = dict(ITEM, isCustomerDiscount=0, customerPrice='11.50', customerPrices=[
            dict(categoryUid='34', salable=0, price=0)])
        terms = evaluate(product, grades=grades, header=dict(RULE, enable=0))
        self.assertEqual(terms['promotions'], [])
        fallback, restricted = terms['membership']['tiers']
        self.assertEqual((fallback['price'],fallback['source']), ('11.50','defaultPrice'))
        self.assertFalse(restricted['salable'])
        self.assertNotIn('price', restricted)

    def test_unknown_grade_preserves_other_member_prices_and_promotions(self):
        grades = {'33': GRADE, '34': dict(GRADE, uid='34', name='Complex', IsExistCustomerCategoryDiscount=True)}
        item = dict(ITEM, customerPrices=[dict(categoryUid='33',price=8)])
        terms = evaluate(item, grades=grades)
        regular, complex_grade = terms['membership']['tiers']
        self.assertEqual(regular['estimatedUnitPrice'],'12.49')
        self.assertEqual(regular['storedTierPrice'],'8')
        self.assertTrue(complex_grade['unverified'])
        self.assertEqual(terms['coverage'],'partial')
        self.assertEqual(len(terms['promotions']),1)

    def test_listing_pagination_must_be_complete_and_consistent(self):
        def reply(path, form):
            self.assertEqual(path, '/Promotion/LoadPromotionsByPage')
            self.assertEqual(form['userId'], '21')
            items = range(1,101) if form['pageIndex']==1 else [101]
            return dict(successed=True, totalRecord=101, contentView=''.join(
                f'<tr data="{key}" data-ruleuserid="20"></tr>' for key in items))
        self.assertEqual(len(d.list_rules(reply,'21')),101)
        with self.assertRaises(d.Unknown):
            d.list_rules(lambda p,f:reply(p, dict(f,pageIndex=1)),'21')
        with self.assertRaises(d.Unknown):
            d.list_rules(lambda p,f:dict(reply(p,f),contentView=''),'21')


if __name__ == '__main__':
    unittest.main()
